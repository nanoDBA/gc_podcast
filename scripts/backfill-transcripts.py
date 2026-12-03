"""Import official Gospel Media captions for the episodes in docs/audio*.xml."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import unicodedata
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urljoin, urlsplit
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET

SITE = "https://www.churchofjesuschrist.org"
ACCOUNT = "1241706627001"
ITUNES = "{http://www.itunes.com/dtds/podcast-1.0.dtd}"
FEEDS = {"en": ("eng", "audio.xml"), "es": ("spa", "audio-es.xml"),
         "pt": ("por", "audio-pt.xml")}
GUID = re.compile(r"gc-(\d{4})-(4|10)-[a-z0-9-]+")
TIMESTAMP = re.compile(r"(?:(\d+):)?(\d{2}):(\d{2})\.(\d{3})")


def fetch(url, headers=None):
    for attempt in range(2):
        try:
            with urlopen(Request(url, headers=headers or {}), timeout=15) as response:
                return response.read().decode("utf-8-sig")
        except HTTPError as error:
            if error.code not in (429, 500, 502, 503, 504) or attempt:
                raise
        except (URLError, TimeoutError):
            if attempt:
                raise


def normalized(title):
    return " ".join(re.findall(r"\w+", unicodedata.normalize("NFKC", title).casefold()))


def title_slug(title):
    ascii_title = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode()
    return "-".join(re.findall(r"[a-z0-9]+", ascii_title.lower().replace("'", "")))


def media_payload(page):
    payload = []
    for chunk in re.findall(r"self\.__next_f\.push\((\[[\s\S]*?\])\)</script>", page):
        record = json.loads(chunk)
        if len(record) > 1 and isinstance(record[1], str):
            payload.append(record[1])

    return "".join(payload)


def media_records(payload):
    """Read the public collection/video page's embedded media data."""
    def walk(value):
        if isinstance(value, dict):
            if value.get("videoId") and value.get("title"):
                yield value
            for child in value.values():
                yield from walk(child)
        elif isinstance(value, list):
            for child in value:
                yield from walk(child)

    for line in payload.splitlines():
        prefix, sep, data = line.partition(":")
        if not sep or not re.fullmatch(r"[a-f0-9]+", prefix):
            continue
        try:
            obj = json.loads(data)
        except ValueError:
            continue
        yield from walk(obj)


def collect_conference(year, month, lang):
    name = f"{'april' if month == '4' else 'october'}-{year}"
    records = defaultdict(dict)
    for slug in (f"{name}-general-conference", name):
        try:
            page = fetch(f"{SITE}/media/collection/{slug}?lang={lang}")
        except HTTPError as error:
            if error.code == 404:
                continue
            raise
        payload = media_payload(page)
        videos = list(media_records(payload))
        uri = re.search(r'"collectionUri":"([^"]+)"', payload)
        if uri and videos:
            # The Media Library uses this same endpoint for its Load More control.
            offset = 24
            while offset < 150:
                query = urlencode(dict(uri=uri[1].lower(), lang=lang, offset=offset, limit=24))
                response = json.loads(fetch(f"{SITE}/media/api/getcollection?{query}"))
                items = response.get("items", [])
                videos.extend(items)
                offset += len(items)
                if not items or offset >= response.get("total", offset):
                    break
        for video in videos:
            if video.get("accountId") == ACCOUNT:
                records[normalized(video["title"])][video["videoId"]] = video
        if records:
            break
    return records


def seconds(duration):
    result = 0
    for part in duration.split(":"):
        result = result * 60 + int(part)
    return result


def millis(timestamp):
    match = TIMESTAMP.fullmatch(timestamp)
    if not match:
        raise ValueError("invalid WebVTT timestamp")
    h, m, s, ms = (int(x or 0) for x in match.groups())
    return ((h * 60 + m) * 60 + s) * 1000 + ms


def stamp(value):
    total, ms = divmod(value, 1000)
    total, s = divmod(total, 60)
    h, m = divmod(total, 60)
    return f"{h:02}:{m:02}:{s:02}.{ms:03}"


def join_captions(files, duration_ms, source):
    cues = set()
    notes = set()
    for file in files:
        header, _, body = file.replace("\r\n", "\n").partition("\n\n")
        timing_maps = [line.strip() for line in header.splitlines()
                       if line.startswith("X-TIMESTAMP-MAP")]
        if not header.startswith("WEBVTT") or any(
            line != "X-TIMESTAMP-MAP=LOCAL:00:00:00.000,MPEGTS:0" for line in timing_maps
        ):
            raise ValueError("unsupported WebVTT timing map")
        for block in re.split(r"\n[ \t]*\n", body.strip()):
            if not block:
                continue
            if block.splitlines()[0].startswith("NOTE"):
                notes.add(block)
                continue
            lines = block.splitlines()
            i = next((i for i, line in enumerate(lines) if " --> " in line), None)
            if i is None or i + 1 == len(lines):
                raise ValueError("unexpected WebVTT block")
            start, rest = lines[i].split(" --> ", 1)
            end = rest.split()[0]
            a, b = millis(start), millis(end)
            if not 0 <= a < b <= duration_ms + 2000:
                raise ValueError("caption timing outside audio")
            cues.add((a, b, "\n".join(line.rstrip() for line in lines[i + 1:])))
    if len(cues) < 3 or max(b for _, b, _ in cues) < duration_ms * 0.65:
        raise ValueError("caption track does not cover most of the recording")
    merged = []
    for start, end, text in sorted(cues):
        if merged and start == merged[-1][1] and text == merged[-1][2]:
            merged[-1] = (merged[-1][0], end, text)
        else:
            merged.append((start, end, text))
    lines = ["WEBVTT", f"NOTE Official Gospel Media captions\n{source}", *sorted(notes)]
    lines.extend(f"{stamp(a)} --> {stamp(b)}\n{text}" for a, b, text in merged)
    return "\n\n".join(lines) + "\n"


def caption_files(video, lang):
    for track in video.get("text_tracks", []):
        if (track.get("kind") in ("subtitles", "captions")
                and same_language(track.get("srclang"), lang)
                and track.get("src", "").startswith("https://")):
            return [track["src"]]
    master_url = next((s["src"] for s in video.get("sources", [])
                       if "mpegurl" in s.get("type", "").lower()
                       and s.get("src", "").startswith("https://")
                       and not s.get("key_systems")), None)
    if not master_url:
        return []
    for line in fetch(master_url).splitlines():
        if not line.startswith("#EXT-X-MEDIA:") or "TYPE=SUBTITLES" not in line:
            continue
        attrs = dict(re.findall(r'([\w-]+)="([^"]*)"', line))
        if not same_language(attrs.get("LANGUAGE"), lang) or "URI" not in attrs:
            continue
        playlist_url = urljoin(master_url, attrs["URI"])
        playlist = fetch(playlist_url)
        if "#EXT-X-ENDLIST" not in playlist:
            raise ValueError("caption playlist is incomplete")
        return [urljoin(playlist_url, line) for line in playlist.splitlines()
                if line and not line.startswith("#")]
    return []


def same_language(value, lang):
    value = (value or "").lower()
    if lang == "pt":
        return value in ("pt", "pt-br", "por")
    return value.split("-")[0] in (lang, FEEDS[lang][0])


def write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(content, encoding="utf-8", newline="\n")
    temporary.replace(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--docs", type=Path, default=Path("docs"))
    parser.add_argument("--language", action="append", choices=FEEDS,
                        help="Limit the backfill to this language. Repeat to select more.")
    parser.add_argument("--workers", type=int, default=6, choices=range(1, 9))
    args = parser.parse_args()
    directory = args.docs / "transcripts"
    index_path = directory / "index.json"
    catalog = json.loads(index_path.read_text(encoding="utf-8")) if index_path.exists() else {}
    episodes = {}
    for lang, (_, filename) in FEEDS.items():
        for item in ET.parse(args.docs / filename).findall("./channel/item"):
            if (guid := item.findtext("guid")) and (date := GUID.fullmatch(guid)):
                title = item.findtext("title") or ""
                title = (title.split(" (Full Session)")[0] if guid.endswith("-full")
                         else title.split(" | ", 1)[-1].rsplit(" | ", 1)[0])
                audio = item.find("enclosure")
                duration = item.findtext(ITUNES + "duration")
                if audio is not None and duration:
                    episodes[lang, guid] = (title, audio.get("url"), seconds(duration), *date.groups())
    selected = {key: value for key, value in episodes.items()
                if not args.language or key[0] in args.language}

    player = fetch(f"https://players.brightcove.net/{ACCOUNT}/default_default/index.min.js")
    public_key = re.search(r'videoCloud:\{policyKey:"([^"]+)"', player)[1]
    playback_headers = {"Accept": "application/json;pk=" + public_key, "Origin": SITE}
    groups = sorted({(year, month, candidate)
                     for (lang, _), (_, _, _, year, month) in selected.items()
                     for candidate in (FEEDS[lang][0], "eng")})
    collections = {}
    collections_by_path = {}

    def collection(group):
        try:
            return collect_conference(*group)
        except (URLError, TimeoutError, ValueError) as error:
            print(f"Collection {group} unavailable: {type(error).__name__}", flush=True)
            return {}

    def get_caption(entry):
        (lang, guid), (title, enclosure, duration, year, month) = entry
        path = directory / lang / f"{guid}.vtt"
        current = catalog.get(lang, {}).get(guid)
        if current and current["enclosure"] == enclosure and path.is_file():
            return lang, guid, "already imported", None
        church_lang = FEEDS[lang][0]
        group = year, month, church_lang
        matches = collections[group].get(normalized(title), {})
        english = episodes.get(("en", guid))
        if not matches and lang != "en" and english:
            english_matches = collections[(year, month, "eng")].get(normalized(english[0]), {})
            if len(english_matches) == 1:
                # Localized audio sometimes ships while an RSS episode still
                # has a speaker-only title. The Media Library video path
                # stays the same across the localized conference collections.
                href = next(iter(english_matches.values())).get("href", "")
                matches = collections_by_path[group].get(urlsplit(href).path, {})
        if len(matches) > 1:
            matches = {k: p for k, p in matches.items()
                       if p.get("duration") and abs(seconds(p["duration"]) - duration) <= 2}
        try:
            if len(matches) == 1:
                page = next(iter(matches.values()))
                href = page.get("href", "")
                if not href.startswith("/video/"):
                    return lang, guid, "unknown media link", None
                source = SITE + "/media" + href
            elif not matches:
                source = f"{SITE}/media/video/{title_slug(english[0] if english else title)}?lang={church_lang}"
                try:
                    payload = media_payload(fetch(source))
                except HTTPError as error:
                    if error.code == 404:
                        return lang, guid, "no title match", None
                    raise
                month_name = "april" if month == "4" else "october"
                if not re.search(rf"/collection/{month_name}-{year}(?:-general-conference)?[?\"/]", payload):
                    return lang, guid, "video conference unverified", None
                matches = {p["videoId"]: p for p in media_records(payload)
                           if p.get("accountId") == ACCOUNT
                           and normalized(p["title"]) == normalized(title)}
                if len(matches) != 1:
                    return lang, guid, "no title match", None
                page = next(iter(matches.values()))
            else:
                return lang, guid, "ambiguous title", None
            video_id = page["videoId"]
            video = json.loads(fetch(
                f"https://edge.api.brightcove.com/playback/v1/accounts/{ACCOUNT}/videos/{video_id}",
                playback_headers))
            if abs(video["duration"] - duration * 1000) > 2000:
                return lang, guid, "audio length differs", None
            urls = caption_files(video, lang)
            if not urls:
                return lang, guid, "no same-language captions", None
            vtt = join_captions([fetch(url) for url in urls], duration * 1000, source)
            write(path, vtt)
            return lang, guid, "imported", {"enclosure": enclosure, "source": source}
        except (URLError, TimeoutError, KeyError, ValueError) as error:
            return lang, guid, f"skipped {type(error).__name__}: {getattr(error, 'code', '')}".strip(), None

    stats = Counter()
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        collections.update(zip(groups, pool.map(collection, groups)))
        for group, titles in collections.items():
            by_path = defaultdict(dict)
            for records in titles.values():
                for video_id, record in records.items():
                    path = urlsplit(record.get("href", "")).path
                    if path.startswith("/video/"):
                        by_path[path][video_id] = record
            collections_by_path[group] = by_path
        for lang, guid, outcome, entry in pool.map(get_caption, sorted(selected.items())):
            stats[lang, outcome] += 1
            if entry:
                catalog.setdefault(lang, {})[guid] = entry
                write(index_path, json.dumps(catalog, ensure_ascii=False, sort_keys=True, indent=2) + "\n")
                print(f"{lang} {guid}: {outcome}", flush=True)
    for (lang, outcome), count in sorted(stats.items()):
        print(f"{lang} {outcome}: {count}", flush=True)


if __name__ == "__main__":
    main()
