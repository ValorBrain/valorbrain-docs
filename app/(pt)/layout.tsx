import { RootDocument, rootMetadata } from '@/components/root-document';

export const metadata = rootMetadata;

/** Root layout of the Portuguese pages: the home and /docs. */
export default function Layout({ children }: LayoutProps<'/'>) {
  return <RootDocument lang="pt-BR">{children}</RootDocument>;
}
