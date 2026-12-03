import { RootDocument, rootMetadata } from '@/components/root-document';

export const metadata = rootMetadata;

/** Root layout of the English pages (/en/docs): <html lang="en">. */
export default function Layout({ children }: LayoutProps<'/en'>) {
  return <RootDocument lang="en">{children}</RootDocument>;
}
