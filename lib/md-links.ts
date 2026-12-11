// remark-stringify writes `&` as `\&` inside link destinations. CommonMark
// readers resolve the escape, but an agent that copies a URL out of a .md
// twin or llms-full.txt gets the backslash and a broken query string
// (`?search=x\&version=latest`). Drop the escape only where a bare `&` cannot
// start a character reference, so the Markdown still parses to the same URL.
// Fenced code is left as written: an escape there is the author's text.

const FENCE = /^\s{0,3}(`{3,}|~{3,})/;
const LINK_DESTINATION = /\]\(<?([^\s()<>]+)/g;
const ESCAPED_AMP = /\\&(?![A-Za-z][A-Za-z0-9]*;|#\d+;|#[xX][\dA-Fa-f]+;)/g;

function unescapeLine(line: string): string {
  if (!line.includes('\\&')) return line;
  return line.replace(LINK_DESTINATION, (match, destination: string) =>
    destination.includes('\\&')
      ? match.slice(0, match.length - destination.length) + destination.replace(ESCAPED_AMP, '&')
      : match,
  );
}

export function unescapeLinkDestinations(markdown: string): string {
  let fence: string | null = null;
  return markdown
    .split('\n')
    .map((line) => {
      const marker = FENCE.exec(line)?.[1];
      if (marker && fence === null) {
        fence = marker;
        return line;
      }
      // a fence closes with the same character, at least as long as it opened
      if (marker && fence !== null && marker[0] === fence[0] && marker.length >= fence.length) {
        fence = null;
        return line;
      }
      return fence === null ? unescapeLine(line) : line;
    })
    .join('\n');
}
