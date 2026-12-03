import * as fs from 'fs/promises';
import * as path from 'path';
import { z } from 'zod';

const language = z.enum(['en', 'es', 'pt']);
const episodeId = /^gc-\d{4}-(?:4|10)-[a-z0-9-]+$/;
const cueLine = /^\d{2}:\d{2}:\d{2}\.\d{3} --> \d{2}:\d{2}:\d{2}\.\d{3}/m;
const httpsUrl = z
  .string()
  .url()
  .refine((value) => value.startsWith('https://'));
const catalogSchema = z.record(
  language,
  z.record(
    z.string().regex(episodeId),
    z.object({
      enclosure: httpsUrl,
      source: httpsUrl.refine((value) =>
        value.startsWith('https://www.churchofjesuschrist.org/media/video/'),
      ),
    }),
  ),
);

export type TranscriptCatalog = z.infer<typeof catalogSchema>;

/** Read the catalog beside the published feeds. A fresh checkout may have none. */
export async function loadTranscripts(directory: string): Promise<TranscriptCatalog> {
  let raw: string;
  try {
    raw = await fs.readFile(path.join(directory, 'index.json'), 'utf-8');
  } catch (error) {
    if ((error as NodeJS.ErrnoException).code === 'ENOENT') return {};
    throw error;
  }

  const catalog = catalogSchema.parse(JSON.parse(raw));
  for (const lang of language.options) {
    for (const guid of Object.keys(catalog[lang] ?? {})) {
      try {
        const file = await fs.readFile(path.join(directory, lang, `${guid}.vtt`), 'utf-8');
        if (/^WEBVTT\r?\n/.test(file) && cueLine.test(file)) continue;
      } catch (error) {
        if ((error as NodeJS.ErrnoException).code !== 'ENOENT') throw error;
      }
      delete catalog[lang]?.[guid];
      console.warn(`Skipping missing or invalid WebVTT for ${lang}/${guid}`);
    }
  }
  return catalog;
}

export function transcriptUrl(
  catalog: TranscriptCatalog,
  lang: string,
  guid: string,
  enclosure: string | undefined,
  feedBaseUrl: string | undefined,
): string | undefined {
  const parsedLang = language.safeParse(lang);
  if (!parsedLang.success || !enclosure || !feedBaseUrl) return;
  const entry = catalog[parsedLang.data]?.[guid];
  if (entry?.enclosure !== enclosure) return;
  return `${feedBaseUrl.replace(/\/$/, '')}/transcripts/${parsedLang.data}/${guid}.vtt`;
}
