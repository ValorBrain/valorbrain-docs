import {
  DEFAULT_LOCALE,
  getPageAlternates,
  getPageImageUrl,
  getPageSourcePath,
  HREFLANG,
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
import {
  breadcrumbJsonLd,
  DOCS_SITE_NAME,
  faqPageJsonLd,
  howToJsonLd,
  JsonLd,
  techArticleJsonLd,
  webPageJsonLd,
  type Crumb,
} from '@/lib/jsonld';
import { getFileDates, type FileDates } from '@/lib/page-dates';
import { extractHowToSteps } from '@/lib/howto';
import { getGuideCard } from '@/lib/guide-card';
import { DOCS_OG_SIZE, docsOgImageAlt } from '@/lib/og';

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
  const pageLocale = (page.locale ?? DEFAULT_LOCALE) as Locale;
  const guide = isGuide(page.slugs);
  const fileDates = getFileDates(getPageSourcePath(page));
  // Only a guide shows its dates; every page carries dateModified in its JSON-LD.
  const dates = guide ? fileDates : undefined;
  const shareImage = guide ? getGuideCard(getPageSourcePath(page)) : undefined;
  const howto = await pageHowTo(page);

  return (
    <DocsPage toc={page.data.toc} full={page.data.full}>
      <JsonLd data={breadcrumbJsonLd(docsBreadcrumb(page, locale))} />
      {!guide && (
        <JsonLd
          data={webPageJsonLd({
            url: page.url,
            name: page.data.title,
            description: page.data.description,
            inLanguage: HREFLANG[pageLocale],
            dateModified: fileDates?.modified,
          })}
        />
      )}
      {guide && (
        <JsonLd
          data={techArticleJsonLd({
            url: page.url,
            headline: page.data.title,
            description: page.data.description,
            inLanguage: HREFLANG[pageLocale],
            datePublished: dates?.published,
            dateModified: dates?.modified,
            image: shareImage?.url ?? getPageImageUrl(page).url,
          })}
        />
      )}
      {guide && page.data.faq && (
        <JsonLd
          data={faqPageJsonLd({
            url: page.url,
            inLanguage: HREFLANG[pageLocale],
            items: page.data.faq,
          })}
        />
      )}
      {howto && (
        <JsonLd
          data={howToJsonLd({
            url: page.url,
            name: howto.name,
            inLanguage: HREFLANG[pageLocale],
            steps: howto.steps,
          })}
        />
      )}
      <DocsTitle>{page.data.title}</DocsTitle>
      <DocsDescription className="mb-0">{page.data.description}</DocsDescription>
      {dates && <GuideDates dates={dates} locale={pageLocale} />}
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
 * The page's procedure, when its frontmatter declares one: the name it gives
 * and the steps read from its own markdown. A declared procedure with fewer
 * than three steps throws, so the build fails instead of shipping an empty
 * HowTo.
 */
async function pageHowTo(page: ReturnType<typeof resolveDocsPage>) {
  const spec = page.data.howto;
  if (!spec) return undefined;
  try {
    return { name: spec.name, steps: extractHowToSteps(await page.data.getText('processed'), spec) };
  } catch (error) {
    throw new Error(`${getPageSourcePath(page)}: ${(error as Error).message}`);
  }
}

/** A page inside guides/ (not the guides index): published as a TechArticle with its dates. */
export function isGuide(slugs: string[]): boolean {
  return slugs.length === 2 && slugs[0] === 'guides';
}

const DATE_LABELS: Record<Locale, { published: string; updated: string; tag: string }> = {
  pt: { published: 'Publicado em', updated: 'atualizado em', tag: 'pt-BR' },
  en: { published: 'Published', updated: 'updated', tag: 'en-US' },
};

/** Calendar day in Brasília (no DST since 2019): what the reader sees and what decides "same day". */
function brasiliaDay(iso: string, tag: string): string {
  return new Intl.DateTimeFormat(tag, {
    day: 'numeric',
    month: 'long',
    year: 'numeric',
    timeZone: 'America/Sao_Paulo',
  }).format(new Date(iso));
}

/**
 * Byline under the description, rendered on the server (fumadocs' PageLastUpdate
 * fills its date in an effect, so crawlers get an empty line): the day it came
 * out and, when it changed on a later day, the day of the last change. Each
 * date is a <time> with the same ISO value the TechArticle carries.
 */
function GuideDates({ dates, locale }: { dates: FileDates; locale: Locale }) {
  const labels = DATE_LABELS[locale];
  const published = brasiliaDay(dates.published, labels.tag);
  const modified = brasiliaDay(dates.modified, labels.tag);
  return (
    <p className="text-sm text-fd-muted-foreground mb-0">
      {`${labels.published} `}
      <time dateTime={dates.published}>{published}</time>
      {modified !== published && (
        <>
          {` · ${labels.updated} `}
          <time dateTime={dates.modified}>{modified}</time>
        </>
      )}
    </p>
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
  // A guide with a card shares the card and the start of its alt; every other
  // page shares the generated 1200x630 image, with an alt that says what it
  // draws. Next fills twitter:image and twitter:image:alt from either.
  const pageLocale = (page.locale ?? DEFAULT_LOCALE) as Locale;
  const guide = isGuide(page.slugs);
  const card = guide ? getGuideCard(getPageSourcePath(page)) : undefined;
  const dates = guide ? getFileDates(getPageSourcePath(page)) : undefined;

  return {
    title: page.data.title,
    description: page.data.description,
    openGraph: {
      images: card
        ? { url: card.url, width: card.width, height: card.height, alt: card.alt }
        : {
            url: getPageImageUrl(page).url,
            ...DOCS_OG_SIZE,
            alt: docsOgImageAlt(page.data.title, page.data.description, pageLocale),
          },
      ...(guide
        ? {
            type: 'article' as const,
            ...(dates?.published && { publishedTime: dates.published }),
            ...(dates?.modified && { modifiedTime: dates.modified }),
          }
        : {}),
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
