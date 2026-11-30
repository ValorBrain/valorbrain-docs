import { DEFAULT_LOCALE, type Locale } from '@/lib/source';

const footerCopy = {
  pt: {
    about: 'Sobre',
    contact: 'Contato',
    privacy: 'Privacidade',
    navLabel: 'Empresa',
    note: 'Documentação do ValorBrain',
  },
  en: {
    about: 'About',
    contact: 'Contact',
    privacy: 'Privacy',
    navLabel: 'Company',
    note: 'ValorBrain documentation',
  },
} as const;

export function SiteFooter({ locale = DEFAULT_LOCALE }: { locale?: Locale }) {
  const copy = footerCopy[locale === 'en' ? 'en' : 'pt'];
  return (
    <footer className="border-t border-fd-border bg-fd-background">
      <div className="mx-auto flex w-full max-w-6xl flex-col gap-3 px-4 py-6 text-sm text-fd-muted-foreground sm:flex-row sm:items-center sm:justify-between sm:px-6">
        <p>{copy.note}</p>
        <nav aria-label={copy.navLabel} className="flex flex-wrap items-center gap-x-5 gap-y-2">
          <a className="hover:text-fd-primary" href="https://valorbrain.com.br/about/">
            {copy.about}
          </a>
          <a className="hover:text-fd-primary" href="https://valorbrain.com.br/contact/">
            {copy.contact}
          </a>
          <a className="hover:text-fd-primary" href="https://valorbrain.com.br/legal/privacy/">
            {copy.privacy}
          </a>
          <a className="hover:text-fd-primary" href="mailto:valorbrain@valor.digital">
            valorbrain@valor.digital
          </a>
          <a className="hover:text-fd-primary" href="https://wa.me/5547991582170">
            WhatsApp +55 47 99158-2170
          </a>
        </nav>
      </div>
    </footer>
  );
}
