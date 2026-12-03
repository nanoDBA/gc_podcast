# General Conference Podcast

Podcast RSS feed generator for general conference audio from The Church of Jesus Christ of Latter-day Saints.

**Website:** [nanodba.github.io/gc_podcast](https://nanodba.github.io/gc_podcast/) has the feed URLs, one-click subscribe buttons and recent conferences, in English, [Español](https://nanodba.github.io/gc_podcast/es/) and [Português](https://nanodba.github.io/gc_podcast/pt/).

## Subscribe

Add a feed URL to your podcast app:

> **On iPhone/iPad:** press and hold a feed link below and choose **Copy Link**. GitHub's copy buttons on code blocks don't always appear on touch screens.

**English:** [https://nanodba.github.io/gc_podcast/audio.xml](https://nanodba.github.io/gc_podcast/audio.xml)
```
https://nanodba.github.io/gc_podcast/audio.xml
```

**Spanish:** [https://nanodba.github.io/gc_podcast/audio-es.xml](https://nanodba.github.io/gc_podcast/audio-es.xml)
```
https://nanodba.github.io/gc_podcast/audio-es.xml
```

**Portuguese:** [https://nanodba.github.io/gc_podcast/audio-pt.xml](https://nanodba.github.io/gc_podcast/audio-pt.xml)
```
https://nanodba.github.io/gc_podcast/audio-pt.xml
```

Works with Apple Podcasts, Overcast, Pocket Casts, Castro, and any RSS reader.

> **Apple Podcasts:** don't paste the URL into Search. Search only finds shows in Apple's directory, and these feeds aren't listed, so you'll get "No Results". Use **Library → ⋯ (top right) → Follow a Show by URL**, or the one-click buttons on the [website](https://nanodba.github.io/gc_podcast/), which has a language picker.

> **Note:** If you fork this repo, your feed URLs will be at `https://YOUR_USERNAME.github.io/gc_podcast/audio.xml`

## What's Included

- **Full Sessions**: Complete session recordings (about 1½–2 hours) with all talks and music
- **Individual Talks**: Each speaker's talk separately (about 7–17 min)
- **Per-Episode Artwork**: Speaker portraits appear next to each talk in supported podcast clients (`<itunes:image>` per item)
- **Episode Transcripts**: Official timed WebVTT captions in English, Spanish, and Portuguese where captions are available for the episode's recording
- **Conference Channel Art**: Channel artwork for each conference and language, chosen by the maintainer (see [CHANNEL_ART.md](CHANNEL_ART.md))
- **Podcasting 2.0 compliant**: Stable `<podcast:guid>` derived from the feed URL so clients can track you across URL changes
- **Three Languages**: English, Spanish, Portuguese — each a separate feed with its own audio
- **Recent Conferences**: The feeds update as episodes are published, covering the current and previous calendar years

## Transcripts

Open an episode's **Transcript** view in a player that supports the Podcasting 2.0 transcript tag. In Pocket Casts, the transcript can be read and searched during playback. Pocket Casts reserves automatic scrolling and highlighting for transcripts it generates itself. Podverse can use the timestamps in the feed's captions for auto-scroll. The Church link in the episode notes opens the original page. [Pocket Casts transcript support](https://support.pocketcasts.com/knowledge-base/episode-transcripts/) · [Podverse transcript player](https://github.com/podverse/podverse-rn/blob/develop/src/components/MediaPlayerCarouselTranscripts.tsx)

Coverage varies by conference and language. Each feed links only to captions matched to its episode audio. Episodes without matching captions continue to play normally.

### Refresh the caption backfill

The WebVTT files live in `docs/transcripts/<en|es|pt>/`. The catalog at `docs/transcripts/index.json` records the audio URL and official Gospel Media source per episode. The RSS generator reads those files locally and adds a `<podcast:transcript type="text/vtt" …/>` tag for each match. The scheduled feed update needs no network access for this step.

With the three current feeds generated in `docs/`, run the optional backfill from the repo root with Python 3.10 or later:

```bash
python scripts/backfill-transcripts.py
npm run feed -- --all-languages --min-year 2025
```

Use the same minimum year as the scheduled publisher (UTC current year minus one). The backfill skips existing files for unchanged audio, matches episodes by title or the shared Gospel Media video path, and checks the caption language and recording duration. It combines the official caption segments when needed. Review its coverage summary and commit the catalog, WebVTT files, and regenerated RSS together. Treat the caption text as Church media, separate from the project's MIT-licensed code. [Church Media Library use and sharing](https://www.churchofjesuschrist.org/tools/help/frequently-asked-questions-about-gospel-media?lang=eng)

## Setup Your Own Feed

### 1. Fork and Configure

1. Fork this repository
2. Enable GitHub Pages: Settings > Pages > Build and deployment > Source: `GitHub Actions`
3. Your feed will be at `https://YOUR_USERNAME.github.io/gc_podcast/audio.xml`

### 2. Scrape Conferences

```bash
npm install

# Scrape recent conferences (last 2 years)
npm run scrape-all -- --recent

# Or scrape a specific range
npm run scrape-all -- -s 2020 -e 2025

# Or scrape all available (1971+)
npm run scrape-all -- --all
```

### 3. Generate Feeds

```bash
# Generate all language feeds
npm run feed -- --all-languages -b https://YOUR_USERNAME.github.io/gc_podcast

# Or single language
npm run feed -- -l eng -b https://YOUR_USERNAME.github.io/gc_podcast
```

### 4. Commit and Push

```bash
git add output/ docs/
git commit -m "Update conference data"
git push
```

## Automated Updates

The GitHub Actions workflow automatically checks for new conference content:

- **Conference window (Apr/Oct 1-13):** Checks 3x daily (8 AM, 12 PM, 8 PM MDT)
- **After the conference (Apr/Oct 14-31):** Daily (8 AM MDT), since individual talks and translated audio can arrive days later
- **Rest of year:** Monthly check on the 15th

This schedule aligns with the Church's [official release timeline](https://www.churchofjesuschrist.org/learn/ways-to-watch-general-conference?lang=eng):

- **Full session audio:** Gospel Library within 24 hours of each session
- **Individual talks:** Gospel Library by Wednesday after conference weekend
- **All languages:** Text within 2 weeks (audio varies)

To trigger manually: Actions > "Update Podcast Feed" > Run workflow

A separate **Feed Health** workflow (`npm run check-feed-health`) checks the published feeds themselves, every 6 hours in the conference window and weekly otherwise. It opens a `feed-health` issue when the feed stops being rebuilt during conference, when full sessions are missing from the Tuesday after conference weekend, when fewer than 25 talks are present 10 days after the Saturday, when sampled MP3 links don't respond, when two episodes share a season and episode number, or when **Pocket Casts shows different channel art than the feed** (it compares Pocket Casts' own server copy with our art, picture to picture, and closes its issue automatically once they match). The thresholds are deliberately looser than the Church's timeline, because Spanish and Portuguese audio can lag.

A monthly **Site Drift** check (`npm run check-drift`, on the 25th) re-scrapes the latest complete conference live and compares it with the saved data, so a change to the Church website is caught weeks before the next conference rather than on conference weekend. It opens a `site-drift` issue on failure and closes it when a later run passes.

## CLI Reference

### Scrape Single Conference

```bash
npm run dev -- -y 2024 -m 4           # April 2024
npm run dev -- -y 2025 -m 10 -l spa   # October 2025, Spanish
```

### Scrape Multiple Conferences

```bash
npm run scrape-all                    # Last 5 years
npm run scrape-all -- --recent        # Last 2 years
npm run scrape-all -- --all           # All (1971+)
npm run scrape-all -- -s 2020 -e 2025 # Specific range
npm run scrape-all -- -l spa          # Spanish
```

### Generate Feed

```bash
npm run feed                                    # English only
npm run feed -- --all-languages                 # All languages
npm run feed -- -l spa -f ./docs/feed-spa.xml   # Custom output
npm run feed -- --no-sessions                   # Talks only
npm run feed -- --no-talks                      # Sessions only
```

## Project Structure

```
gc_podcast/
├── src/
│   ├── index.ts            # CLI for single-conference scrape
│   ├── scraper.ts          # Conference scraping (API-first w/ HTML fallbacks)
│   ├── scrape-all.ts       # Batch scraping across year ranges
│   ├── rss-generator.ts    # RSS / Podcasting 2.0 feed generator
│   ├── generate-feed.ts    # CLI for feed generation
│   ├── generate-index.ts   # CLI that builds docs/index.html from feed data
│   ├── image-extractor.ts  # IIIF hash parsing + canonical image URL builder
│   ├── html-parser.ts      # HTML parsing utilities
│   ├── languages.ts        # Per-language channel config (eng/spa/por)
│   ├── logger.ts           # Structured JSON logging
│   ├── migrations.ts       # Schema version enforcement + migration registry
│   ├── schemas.ts          # zod runtime validation for scraped data
│   ├── types.ts            # TypeScript types
│   ├── uuid.ts             # UUID v5 (for podcast:guid)
│   └── version.ts          # Package version → RSS <generator> tag
├── output/                 # Scraped conference JSON (one file per conf × language)
├── docs/                   # GitHub Pages (auto-generated, committed)
│   ├── audio.xml           # English feed
│   ├── audio-es.xml        # Spanish feed
│   ├── audio-pt.xml        # Portuguese feed
│   ├── index.html          # Landing page (generate-index.ts)
│   └── transcripts/        # WebVTT files and matching-audio catalog
├── tests/                  # vitest unit + integration tests
├── SPEC.md                 # Authoritative data-format & stability spec
└── .github/workflows/
    ├── update-feed.yml     # Scheduled scrape + feed regeneration
    ├── codeql.yml          # CodeQL security scanning
    └── dependency-review.yml  # PR dependency review
```

See [SPEC.md](./SPEC.md) for the authoritative data-format specification, stability guarantees, and change log.

## Data Format

Conference data is stored as JSON. See [SPEC.md](./SPEC.md) for the authoritative schema and stability guarantees.

```json
{
  "scraped_at": "2026-04-20T12:00:00.000Z",
  "version": "1.0",
  "conference": {
    "year": 2026,
    "month": 4,
    "name": "April 2026 general conference",
    "conference_image_url": "https://www.churchofjesuschrist.org/imgs/<hash>/square/3000,3000/0/default",
    "sessions": [
      {
        "name": "Saturday Morning Session",
        "audio": { "url": "...", "duration_ms": 7032458 },
        "talks": [
          {
            "title": "Talk Title",
            "image_url": "https://www.churchofjesuschrist.org/imgs/<hash>/full/!1400,1400/0/default.jpg",
            "speaker": {
              "name": "Elder Name",
              "role_tag": "quorum-of-the-twelve",
              "calling": "Of the Quorum of the Twelve Apostles",
              "role_observed": "current",
              "bio_url": "https://www.churchofjesuschrist.org/learn/elder-name?lang=eng",
              "image_url": "https://www.churchofjesuschrist.org/imgs/<hash>/full/!1400,1400/0/default.jpg"
            },
            "audio": { "url": "...", "duration_ms": 795561 }
          }
        ]
      }
    ]
  }
}
```

### Speaker Role Tags

| Role Tag | Description |
|----------|-------------|
| `first-presidency` | President, First/Second Counselor |
| `quorum-of-the-twelve` | Members of the Quorum of the Twelve |
| `null` | All other speakers |

### Speaker `role_observed` semantics

| Value | Meaning |
|-------|---------|
| `"current"` (default) | `role_tag` / `calling` reflect what the church page shows *today*. For older talks this may not match the speaker's role at the time they gave the talk. |
| `"at-time-of-talk"` | Role resolved to the calling active at the conference date (reserved for future enrichment). |

See [SPEC.md §12.9](./SPEC.md) for the full temporal-role discussion.

### Schema version

The `version` field (currently `"1.0"`) is enforced at runtime. A mismatched version causes both the scraper and the feed generator to refuse the file rather than silently consuming stale data. Add migrations under `src/migrations.ts` to support future bumps.

## Development

### Testing

```bash
npm test              # Run the full test suite (vitest)
npm run test:watch    # Watch mode
npm run lint          # ESLint (src + tests)
npm run format        # Prettier write
npm run format:check  # Prettier check (CI)
```

### Quality gates

Every push runs in CI:
- TypeScript type-check (`tsc --noEmit`)
- ESLint
- Full vitest suite
- CodeQL static analysis (JavaScript/TypeScript)
- Dependency review (pull requests)

See [.github/SECURITY.md](./.github/SECURITY.md) for security-reporting posture.

## License

MIT

## Disclaimer

Unofficial project. The feeds link to audio hosted by The Church of Jesus Christ of Latter-day Saints. The repository also includes official Gospel Media captions for supported episodes. Audio, imagery, and captions remain the property of their respective rights holders.
