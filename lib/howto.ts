import type { Heading, List, Nodes, RootContent } from 'mdast';
import { fromMarkdown } from 'mdast-util-from-markdown';
import { gfmFromMarkdown } from 'mdast-util-gfm';
import { toString } from 'mdast-util-to-string';
import { gfm } from 'micromark-extension-gfm';

/**
 * Steps of a page's procedure, read from the page's own markdown, for its
 * HowTo JSON-LD. The page opts in with `howto` in its frontmatter; the steps
 * are never written twice, so the structured data can't drift from what the
 * reader sees.
 *
 * Two shapes count as steps, looked for in this order inside the scope (the
 * section whose heading is `section`, down to the next heading of the same or
 * a higher level; the whole page when `section` is left out):
 *
 * 1. Numbered headings at one level ("## 1. MCP token", "## Step 1: count
 *    retrievals", "## Passo 1: ..."), numbered 1..n, at least MIN_STEPS of
 *    them. Each heading is a step; its name is the heading without the number
 *    and its text is everything under it, code included (the command is the
 *    instruction), down to the next heading. They come first so that a list
 *    inside one step is not taken for the whole procedure.
 * 2. The first ordered list in the scope, at its top level, with at least
 *    MIN_STEPS items. Each item is a step; its text is the item's text,
 *    nested lists included.
 *
 * Fewer than MIN_STEPS steps is an error: a page that declares a procedure
 * and has none fails the build instead of shipping an empty HowTo.
 */
export const MIN_STEPS = 3;

export interface HowToSpec {
  /** The task, in the reader's words. */
  name: string;
  /** Heading text of the section that holds the steps; the whole page when absent. */
  section?: string;
}

export interface ExtractedStep {
  /** Set for heading steps: the heading without its number. */
  name?: string;
  text: string;
  /** Set for heading steps: the heading's anchor on the page. */
  anchor?: string;
}

/** A heading as fumadocs writes it in processed markdown: "Title [#anchor]". */
const HEADING_ID = /\s*\[#([^\]\s]+)\]\s*$/;
const NUMBERED_HEADING = [/^(\d+)[.)]\s+(.+)$/, /^(?:step|passo|etapa)\s+(\d+)\s*[:.)–—-]\s*(.+)$/i];

function normalize(text: string): string {
  return text.replace(/\s+/g, ' ').trim();
}

function headingParts(node: Heading): { text: string; anchor?: string } {
  const raw = toString(node);
  const match = HEADING_ID.exec(raw);
  return match ? { text: normalize(raw.slice(0, match.index)), anchor: match[1] } : { text: normalize(raw) };
}

/** Visible text of a block: paragraphs, list items, table cells and code. Raw HTML is left out. */
function blockText(node: Nodes): string {
  switch (node.type) {
    case 'html':
    case 'definition':
    case 'thematicBreak':
      return '';
    case 'code':
      return node.value.replace(/\s+$/u, '');
    case 'list':
    case 'listItem':
    case 'blockquote':
      return node.children.map((child) => blockText(child)).filter(Boolean).join('\n\n');
    case 'table':
    case 'tableRow':
      return node.children.map((child) => blockText(child)).filter(Boolean).join(' ');
    default:
      return normalize(toString(node));
  }
}

function scopeOf(children: RootContent[], section: string | undefined): RootContent[] {
  if (section === undefined) return children;
  const wanted = normalize(section);
  const start = children.findIndex((node) => node.type === 'heading' && headingParts(node).text === wanted);
  if (start === -1) throw new Error(`no heading ${JSON.stringify(section)}`);
  const depth = (children[start] as Heading).depth;
  const end = children.findIndex((node, i) => i > start && node.type === 'heading' && node.depth <= depth);
  return children.slice(start + 1, end === -1 ? undefined : end);
}

function listSteps(scope: RootContent[]): ExtractedStep[] | undefined {
  const list = scope.find((node): node is List => node.type === 'list' && node.ordered === true && node.children.length >= MIN_STEPS);
  return list?.children.map((item) => ({ text: blockText(item).replace(/^\n+/u, '') }));
}

function numbered(node: Heading): { n: number; name: string; anchor?: string } | undefined {
  const { text, anchor } = headingParts(node);
  for (const pattern of NUMBERED_HEADING) {
    const match = pattern.exec(text);
    if (match) return { n: Number(match[1]), name: normalize(match[2]), anchor };
  }
  return undefined;
}

function headingSteps(scope: RootContent[]): ExtractedStep[] | undefined {
  const depths = scope.filter((node): node is Heading => node.type === 'heading' && numbered(node) !== undefined).map((node) => node.depth);
  if (depths.length === 0) return undefined;
  const depth = Math.min(...depths);
  const steps: ExtractedStep[] = [];
  for (let i = 0; i < scope.length; i++) {
    const node = scope[i];
    if (node.type !== 'heading' || node.depth !== depth) continue;
    const step = numbered(node);
    if (!step || step.n !== steps.length + 1) continue;
    const body: string[] = [];
    for (let j = i + 1; j < scope.length && scope[j].type !== 'heading'; j++) body.push(blockText(scope[j]));
    steps.push({ name: step.name, text: body.filter(Boolean).join('\n\n').replace(/^\n+/u, '') || step.name, anchor: step.anchor });
  }
  return steps;
}

/** The steps of `spec` in `markdown` (the page's processed markdown). Throws when there are fewer than MIN_STEPS. */
export function extractHowToSteps(markdown: string, spec: HowToSpec): ExtractedStep[] {
  // GFM, as fumadocs renders the page (remark-gfm): a table is cells, not a paragraph of pipes.
  const tree = fromMarkdown(markdown, { extensions: [gfm()], mdastExtensions: [gfmFromMarkdown()] });
  const scope = scopeOf(tree.children, spec.section);
  const byHeading = headingSteps(scope);
  const steps = (byHeading && byHeading.length >= MIN_STEPS ? byHeading : listSteps(scope)) ?? byHeading ?? [];
  const where = spec.section === undefined ? 'the page' : `section ${JSON.stringify(spec.section)}`;
  if (steps.length < MIN_STEPS) {
    throw new Error(`howto ${JSON.stringify(spec.name)}: ${where} has ${steps.length} steps, needs an ordered list or numbered headings with at least ${MIN_STEPS}`);
  }
  const empty = steps.findIndex((step) => !step.text);
  if (empty !== -1) throw new Error(`howto ${JSON.stringify(spec.name)}: step ${empty + 1} in ${where} has no text`);
  return steps;
}
