import { execFileSync } from 'node:child_process';

/** First and last commit that touched a file, ISO 8601 as git prints it (with the committer's offset). */
export interface FileDates {
  published: string;
  modified: string;
}

/** Source of the docs home (/), dated with the docs pages: its WebPage and its sitemap <lastmod>. */
export const HOME_SOURCE = 'app/(pt)/(home)/page.tsx';

let byFile: Map<string, FileDates> | undefined;

/**
 * Commit dates of every file under content/docs and of the home source, from one `git log` walk
 * (newest first): the first date seen for a path is its last change, the last
 * one is the commit that added it. Renames are followed, so a guide whose slug
 * changed keeps the day it was first published. Same source as the sitemap's
 * lastmod (app/sitemap.ts), so `dateModified` and `<lastmod>` agree.
 *
 * The deploy builds in a worktree of the full clone; outside a git checkout
 * the map is empty and the dates are left out. In a shallow clone (CI) every
 * file dates from the one commit fetched, which is enough to check the shape.
 */
function load(): Map<string, FileDates> {
  const dates = new Map<string, FileDates>();
  const record = (path: string, date: string) => {
    const seen = dates.get(path);
    if (seen) seen.published = date;
    else dates.set(path, { published: date, modified: date });
  };
  try {
    const log = execFileSync(
      'git',
      ['log', '-M', '--format=%x00%cI', '--name-status', '--', 'content/docs', HOME_SOURCE],
      { encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'], maxBuffer: 64 * 1024 * 1024 },
    );
    // Older name of a file -> its name at HEAD, filled as the walk meets renames.
    const renamedTo = new Map<string, string>();
    let date: string | undefined;
    for (const line of log.split('\n')) {
      if (line.startsWith('\0')) {
        date = line.slice(1);
        continue;
      }
      const [status, ...paths] = line.split('\t');
      if (!date || !status || paths.length === 0) continue;
      const path = paths[paths.length - 1];
      const current = renamedTo.get(path) ?? path;
      record(current, date);
      if (status.startsWith('R') && paths.length === 2) renamedTo.set(paths[0], current);
    }
  } catch {
    dates.clear();
  }
  return dates;
}

/** Dates of a file by its repository path (`content/docs/...` or HOME_SOURCE), or undefined when git has none. */
export function getFileDates(repoPath: string): FileDates | undefined {
  byFile ??= load();
  return byFile.get(repoPath);
}

/**
 * `Last-Modified` of the page rendered from a file: its last commit as an
 * HTTP-date in GMT (RFC 9110 §5.6.7), the same instant as the page's JSON-LD
 * `dateModified` and its sitemap `<lastmod>`. Undefined when git has no date.
 */
export function lastModifiedHeader(repoPath: string): string | undefined {
  const modified = getFileDates(repoPath)?.modified;
  if (!modified) return undefined;
  const date = new Date(modified);
  return Number.isNaN(date.getTime()) ? undefined : date.toUTCString();
}
