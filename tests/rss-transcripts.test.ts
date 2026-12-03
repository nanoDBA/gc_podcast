import { mkdtemp, mkdir, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { describe, expect, it } from 'vitest';
import { generateRssFeed } from '../src/rss-generator.js';
import { loadTranscripts } from '../src/transcripts.js';
import type { ConferenceOutput } from '../src/types.js';

const guid = 'gc-2026-4-saturday-morning-session-11test';
const audio = 'https://example.test/talk.mp3';
const source = 'https://www.churchofjesuschrist.org/media/video/test?lang=spa';
const transcript = { enclosure: audio, source };
const catalog = { es: { [guid]: transcript } };
const conference: ConferenceOutput[] = [
  {
    scraped_at: '2026-04-07T12:00:00Z',
    version: '1.0',
    conference: {
      year: 2026,
      month: 4,
      name: 'Conferencia General de abril de 2026',
      url: 'https://example.test/conference',
      language: 'spa',
      sessions: [
        {
          name: 'Sesión del sábado por la mañana',
          slug: 'saturday-morning-session',
          order: 1,
          url: 'https://example.test/session',
          audio: { url: 'https://example.test/session.mp3', duration_ms: 6_000_000 },
          talks: [
            {
              title: 'Un discurso',
              slug: '11test',
              order: 1,
              url: 'https://example.test/talk',
              audio: { url: audio, duration_ms: 600_000 },
              speaker: { name: 'Test Speaker', role_tag: null },
            },
          ],
        },
      ],
    },
  },
];

describe('feed transcripts', () => {
  it('links eligible episodes to the WebVTT on the feed host', () => {
    const feed = generateRssFeed(conference, {
      language: 'spa',
      transcripts: catalog,
      feedBaseUrl: 'https://owner.github.io/fork',
    });
    const item = feed.match(/<item>[\s\S]*?<\/item>/)?.[0];
    expect(item).toContain(guid);
    expect(item).toContain(`<link>https://example.test/talk</link>`);
    expect(item).toContain(
      `<podcast:transcript url="https://owner.github.io/fork/transcripts/es/${guid}.vtt" type="text/vtt" language="es" rel="captions"/>`,
    );
    expect(feed.match(/<podcast:transcript\b/g)).toHaveLength(1);
  });

  it('skips captions for another language or a replaced audio file', () => {
    expect(generateRssFeed(conference, { language: 'eng', transcripts: catalog })).not.toContain(
      '<podcast:transcript',
    );
    expect(
      generateRssFeed(conference, {
        language: 'spa',
        transcripts: { es: { [guid]: { ...transcript, enclosure: audio + '?new' } } },
      }),
    ).not.toContain('<podcast:transcript');
  });

  it('loads a caption only when its WebVTT file is present', async () => {
    const directory = await mkdtemp(join(tmpdir(), 'gc-transcripts-'));
    try {
      expect(await loadTranscripts(directory)).toEqual({});
      await mkdir(join(directory, 'es'));
      await writeFile(join(directory, 'index.json'), JSON.stringify(catalog));
      expect(await loadTranscripts(directory)).toEqual({ es: {} });
      await writeFile(join(directory, 'es', `${guid}.vtt`), 'WEBVTT\n');
      expect(await loadTranscripts(directory)).toEqual({ es: {} });
      await writeFile(
        join(directory, 'es', `${guid}.vtt`),
        'WEBVTT\n\n00:00:01.000 --> 00:00:02.000\nSynthetic caption\n',
      );
      expect(await loadTranscripts(directory)).toEqual(catalog);
    } finally {
      await rm(directory, { recursive: true, force: true });
    }
  });
});
