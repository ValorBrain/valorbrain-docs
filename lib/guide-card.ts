import { existsSync, readFileSync } from 'node:fs';
import { join } from 'node:path';

/** A guide's card: the image its MDX embeds from public/guides/, used as the page's share image. */
export interface GuideCard {
  /** Path on the docs host, e.g. /guides/<slug>-en.png. */
  url: string;
  width?: number;
  height?: number;
  /**
   * The start of the card's alt text, up to SHARE_ALT_MAX characters, for
   * og:image:alt and twitter:image:alt. Undefined when the <img> has no alt.
   */
  alt?: string;
}

/** X reads twitter:image:alt up to 420 characters; og:image:alt gets the same text. */
export const SHARE_ALT_MAX = 420;

// A quoted value may hold a ">" (an alt can), so it doesn't end the tag.
const IMG_TAG = /<img\b(?:"[^"]*"|[^>"])*>/g;
const SRC = /\bsrc="(\/guides\/[^"]+\.(?:png|jpe?g|webp))"/;
const ALT = /\balt="([^"]*)"/;
const WIDTH = /\bwidth=\{(\d+)\}/;
const HEIGHT = /\bheight=\{(\d+)\}/;
/**
 * End of a sentence: . ! ? or … (and any closing quote or bracket), then the
 * end of the text or a space before a capital, a digit or an opening quote.
 * "scheduled ... with" and "2.1.329" are not ends.
 */
const SENTENCE_END = /[.!?…]["”’)\]]*(?=\s+[\p{Lu}\p{N}"“‘(¿¡]|\s*$)/gu;

const cache = new Map<string, GuideCard | undefined>();

const length = (text: string) => [...text].length;

/**
 * The alt a share preview can carry. Card alts run to ~1,200 characters
 * (title, scene, then every panel); the preview gets the whole sentences from
 * the start that fit in max (SHARE_ALT_MAX), which is the title and usually
 * the scene. A first sentence longer than that is cut at a word, with an
 * ellipsis.
 */
export function shareAlt(alt: string, max = SHARE_ALT_MAX): string {
  const text = alt.replace(/\s+/g, ' ').trim();
  if (length(text) <= max) return text;
  let fits = '';
  for (const end of text.matchAll(SENTENCE_END)) {
    const start = text.slice(0, end.index + end[0].length);
    if (length(start) > max) break;
    fits = start;
  }
  if (fits) return fits;
  const head = [...text].slice(0, max - 1).join('');
  const space = head.lastIndexOf(' ');
  return `${(space > 0 ? head.slice(0, space) : head).replace(/[\s,;:–—-]+$/, '')}…`;
}

/**
 * The first <img> of a guide's source that points at a file under
 * public/guides/ that exists. Cards go after the opening paragraphs, so that
 * image is the card; a guide without one keeps the generated og image. Read
 * from the MDX at build time, so a new card becomes the share image, with the
 * start of its alt, without touching the frontmatter.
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
      const text = tag.match(ALT)?.[1];
      const alt = text?.trim() ? shareAlt(text) : undefined;
      card = { url, width, height, alt };
    }
  } catch {
    card = undefined;
  }
  cache.set(repoPath, card);
  return card;
}
