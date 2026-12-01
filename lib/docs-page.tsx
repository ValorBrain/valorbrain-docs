import {
  DEFAULT_LOCALE,
  getPageAlternates,
  getPageImageUrl,
  getPageSourcePath,
  source,
  type Locale,
} from '@/lib/source';
import {
  DocsBody,
  DocsDescription,
  DocsPage,
  DocsTitle,
  MarkdownCopyButton,
  ViewOptionsPopover,
} from 'fumadocs-ui/layouts/notebook/page';
import { notFound } from 'next/navigation';
import type { Metadata } from 'next';
import { createRelativeLink } from 'fumadocs-ui/mdx';
import { getMDXComponents } from '@/components/mdx';
import { GuideCta, guideCtaSlug } from '@/components/guide-cta';
import { gitConfig, SITE_URL } from '@/lib/shared';
import { breadcrumbJsonLd, DOCS_SITE_NAME, JsonLd, type Crumb } from '@/lib/jsonld';

type Slug = string[] | undefined;

export function resolveDocsPage(slug: Slug, locale: Locale) {
  const page = source.getPage(slug, locale);
  if (!page) notFound();
  return page;
}

export async function DocsPageView({ slug, locale }: { slug: Slug; locale: Locale }) {
  const page = resolveDocsPage(slug, locale);
  const MDX = page.data.body;
  // Public twin (`/docs/x.md`), not the internal route behind the rewrite.
  const markdownUrl = `${page.url}.md`;
  const ctaSlug = guideCtaSlug(page.slugs);

  return (
    <DocsPage toc={page.data.toc} full={page.data.full}>
      <JsonLd data={breadcrumbJsonLd(docsBreadcrumb(page, locale))} />
      <DocsTitle>{page.data.title}</DocsTitle>
      <DocsDescription className="mb-0">{page.data.description}</DocsDescription>
      <div className="flex flex-row gap-2 items-center border-b pb-6">
        <MarkdownCopyButton markdownUrl={markdownUrl} />
        <ViewOptionsPopover
          markdownUrl={markdownUrl}
          githubUrl={`https://github.com/${gitConfig.user}/${gitConfig.repo}/blob/${gitConfig.branch}/${getPageSourcePath(page)}`}
        />
      </div>
      <DocsBody>
        <MDX
          components={getMDXComponents({
            // this allows you to link to other pages with relative file paths
            a: createRelativeLink(source, page),
          })}
        />
      </DocsBody>
      {/* Outside DocsBody (no prose styles), before the prev/next footer. */}
      {ctaSlug && <GuideCta slug={ctaSlug} locale={locale} />}
    </DocsPage>
  );
}

/**
 * Breadcrumb of a docs page: the docs home, then every page above it by URL
 * (the locale's introduction, the section index, ...), then the page. A level
 * with no page of its own in the page's locale is skipped, so every item is a
 * page that answers 200. Always at least two items.
 */
export function docsBreadcrumb(page: ReturnType<typeof resolveDocsPage>, locale: Locale): Crumb[] {
  const pageLocale = page.locale ?? locale;
  const crumbs: Crumb[] = [{ name: DOCS_SITE_NAME, url: `${SITE_URL}/` }];
  for (let depth = 0; depth < page.slugs.length; depth++) {
    const above = source.getPage(page.slugs.slice(0, depth), locale);
    if (above && (above.locale ?? DEFAULT_LOCALE) === pageLocale) {
      crumbs.push({ name: above.data.title, url: above.url });
    }
  }
  crumbs.push({ name: page.data.title, url: page.url });
  return crumbs;
}

export function docsMetadata(slug: Slug, locale: Locale): Metadata {
  const page = resolveDocsPage(slug, locale);

  return {
    title: page.data.title,
    description: page.data.description,
    openGraph: {
      images: getPageImageUrl(page).url,
    },
    alternates: {
      canonical: page.url,
      languages: getPageAlternates(page),
    },
  };
}

/** Static params for one locale, from the loader's i18n-aware output. */
export function docsStaticParams(locale: Locale) {
  return source
    .generateParams()
    .filter((p) => p.lang === locale)
    .map((p) => ({ slug: p.slug }));
}

export const DEFAULT_LANG_PARAM = DEFAULT_LOCALE;
