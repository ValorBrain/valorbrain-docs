import { existsSync, readFileSync } from 'node:fs';
import { join } from 'node:path';

/** A guide's card: the image its MDX embeds from public/guides/, used as the page's share image. */
export interface GuideCard {
  /** Path on the docs host, e.g. /guides/<slug>-en.png. */
  url: string;
  width?: number;
  height?: number;
}

const IMG_TAG = /<img\b[^>]*>/g;
const SRC = /\bsrc="(\/guides\/[^"]+\.(?:png|jpe?g|webp))"/;
const WIDTH = /\bwidth=\{(\d+)\}/;
const HEIGHT = /\bheight=\{(\d+)\}/;

const cache = new Map<string, GuideCard | undefined>();

/**
 * The first <img> of a guide's source that points at a file under
 * public/guides/ that exists. Cards go after the opening paragraphs, so that
 * image is the card; a guide without one keeps the generated og image. Read
 * from the MDX at build time, so a new card becomes the share image without
 * touching the frontmatter.
 */
export function getGuideCard(repoPath: string): GuideCard | undefined {
  if (cache.has(repoPath)) return cache.get(repoPath);
  let card: GuideCard | undefined;
  try {
    const source = readFileSync(join(process.cwd(), repoPath), 'utf8');
    const tag = [...source.matchAll(IMG_TAG)].map((m) => m[0]).find((t) => SRC.test(t));
    const url = tag?.match(SRC)?.[1];
    if (tag && url && existsSync(join(process.cwd(), 'public', url))) {
      const width = Number(tag.match(WIDTH)?.[1]) || undefined;
      const height = Number(tag.match(HEIGHT)?.[1]) || undefined;
      card = { url, width, height };
    }
  } catch {
    card = undefined;
  }
  cache.set(repoPath, card);
  return card;
}
