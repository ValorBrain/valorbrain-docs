import { readFileSync } from 'node:fs';
import { join } from 'node:path';

/**
 * Frontmatter `howto` of a docs page: which section holds the procedure and
 * what the procedure is called. Opt-in, so only a page whose section really is
 * a sequence of steps the reader runs gets a HowTo.
 */
export interface HowToSource {
  /** What the reader gets done, in the page's language. */
  name: string;
  /** Text of the heading (##, ### or ####) whose numbered list holds the steps, exactly as written. */
  section: string;
  /** ISO 8601 duration the page states for the procedure (PT15M), when it states one. */
  totalTime?: string;
}

export interface HowToStepData {
  /** The bold lead of the item ("**Revoke the token.** ..."), when it has one. */
  name?: string;
  /** The whole item as plain text, nested bullets and code included. */
  text: string;
}

/** HowTo needs a real sequence: fewer steps than this is a sentence, not a procedure. */
export const MIN_STEPS = 3;

const HEADING = /^(#{1,6})\s+(.*?)\s*#*\s*$/;
const ITEM = /^(\d{1,3})[.)]\s+(.*)$/;
const FENCE = /^\s*(```|~~~)/;
/**
 * A bold sentence that opens the item ("**Revoke the token.** ..." or
 * "**Revoke the token**. ..."): the step's title. A bold UI label inside a
 * sentence ("**Add MCP** → **Add custom MCP**") is not one.
 */
const BOLD_LEAD = /^\*\*(.+?[.:!?])\*\*|^\*\*(.+?)\*\*[.:](?:\s|$)/;

/**
 * Plain text of MDX inline content, as a reader sees it: no emphasis marks,
 * no backticks, link text without the URL, no JSX or HTML tags, no escapes.
 */
export function plainText(markdown: string): string {
  // Inline code first, kept verbatim: a `*` or `[` inside it is not markup.
  const code: string[] = [];
  const text = markdown
    .replace(/`([^`]*)`/g, (_, inner: string) => `\u0000${code.push(inner) - 1}\u0000`)
    .replace(/!\[[^\]]*\]\([^)]*\)/g, '')
    .replace(/\[([^\]]*)\]\([^)]*\)/g, '$1')
    .replace(/<\/?[A-Za-z][^>]*>/g, '')
    .replace(/\*\*([^*]+)\*\*/g, '$1')
    .replace(/(^|[^*\w])\*([^*\s][^*]*?)\*(?![*\w])/g, '$1$2')
    .replace(/\\([\\`*_{}[\]()#+\-.!<>|])/g, '$1');
  return text
    .replace(/\u0000(\d+)\u0000/g, (_, i: string) => code[Number(i)])
    .replace(/\s+/g, ' ')
    .trim();
}

/**
 * One list item's source lines as plain text: prose without markup or list
 * markers, code from an indented block as written, fences left out.
 */
function itemText(lines: string[]): string {
  const parts: string[] = [];
  let inFence = false;
  for (const line of lines) {
    if (FENCE.test(line)) {
      inFence = !inFence;
      continue;
    }
    const bare = inFence ? line.trim() : plainText(line.trim().replace(/^(?:[-*+]|\d{1,3}[.)])\s+/, ''));
    if (bare) parts.push(bare);
  }
  return parts.join(' ').replace(/\s+/g, ' ').trim();
}

/**
 * The steps of a procedure: the first top-level numbered list right under the
 * heading `section`, read from the page's MDX source. An item runs until the
 * next item; indented lines (nested bullets, indented code, continuation
 * paragraphs) belong to it. Anything else at column 0 after a blank line (a
 * paragraph, a bullet list, a code fence, the next heading) ends the list, as
 * it ends the <ol> the page renders, so every step is an <li> of one list.
 *
 * Throws when the section is missing or its list has fewer than MIN_STEPS
 * items: a page that asks for a HowTo and has no steps fails the build instead
 * of publishing an empty one.
 */
export function extractSteps(mdx: string, section: string, where = 'page'): HowToStepData[] {
  const lines = mdx.split('\n');
  let inFence = false;
  let start = -1;
  let level = 0;
  for (let i = 0; i < lines.length; i++) {
    if (FENCE.test(lines[i])) inFence = !inFence;
    if (inFence) continue;
    const h = HEADING.exec(lines[i]);
    if (h && h[2] === section) {
      start = i + 1;
      level = h[1].length;
      break;
    }
  }
  if (start < 0) throw new Error(`howto: ${where} has no heading "${section}"`);

  const items: string[][] = [];
  let current: string[] | undefined;
  let previousBlank = true;
  inFence = false;
  for (let i = start; i < lines.length; i++) {
    const line = lines[i];
    const fence = FENCE.test(line);
    if (current && inFence) {
      current.push(line);
      if (fence) inFence = false;
      continue;
    }
    if (!current && fence) {
      inFence = !inFence;
      continue;
    }
    if (!current && inFence) continue;
    const h = HEADING.exec(line);
    if (h) {
      if (current || h[1].length <= level) break;
      continue;
    }
    const item = ITEM.exec(line);
    if (item && (current || item[1] === '1')) {
      current = [item[2]];
      items.push(current);
      previousBlank = false;
      continue;
    }
    if (!current) continue;
    if (line.trim() === '') {
      previousBlank = true;
      continue;
    }
    if (/^\s/.test(line)) {
      if (fence) inFence = true;
      current.push(line);
      previousBlank = false;
      continue;
    }
    // Column 0, not an item: a lazy continuation of the item's paragraph, or the end of the list.
    if (previousBlank || /^([-*+]\s|>|<|\||```|~~~)/.test(line)) break;
    current.push(line);
  }

  if (items.length < MIN_STEPS) {
    throw new Error(
      `howto: ${where}, section "${section}" has ${items.length} numbered steps, at least ${MIN_STEPS} needed`,
    );
  }
  return items.map((item) => {
    const lead = BOLD_LEAD.exec(item[0].trim());
    const name = lead ? plainText(lead[1] ?? lead[2]).replace(/[.:;,]+$/, '') : undefined;
    return { ...(name && { name }), text: itemText(item) };
  });
}

const cache = new Map<string, HowToStepData[]>();

/** Steps of the page at repoPath (`content/docs/...`), read once per build. */
export function getHowToSteps(repoPath: string, howto: HowToSource): HowToStepData[] {
  const key = `${repoPath}\0${howto.section}`;
  const seen = cache.get(key);
  if (seen) return seen;
  const mdx = readFileSync(join(process.cwd(), repoPath), 'utf8');
  const steps = extractSteps(mdx, howto.section, repoPath);
  cache.set(key, steps);
  return steps;
}
