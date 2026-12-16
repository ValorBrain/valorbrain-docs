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

// The company's WhatsApp, the business number the team answers (not a person's own phone).
// Same number as valorbrain.com.br src/content/sales-channels.ts; scripts/check-seo.py checks the link.
// The link carries the account's JID, registered before the ninth digit; the text is the phone
// with the 9 after the area code (#563), and check-contact.py fails a build that publishes it without.
// WHATSAPP_DISPLAY is also the Organization telephone of the JSON-LD (ORGANIZATION_TELEPHONE in
// lib/jsonld.tsx), word for word: the audit counts the schema phone only when this text matches it.
const WHATSAPP_URL = 'https://wa.me/554791787270';
const WHATSAPP_DISPLAY = '+55 47 99178-7270';

export function SiteFooter({ locale = DEFAULT_LOCALE }: { locale?: Locale }) {
  const copy = footerCopy[locale === 'en' ? 'en' : 'pt'];
  // Year of the build, as valorbrain.com.br writes its own ("© 2026 ValorBrain · ...").
  // The Agent Readiness audit reads the copyright year of the site footer as a freshness signal.
  const year = new Date().getFullYear();
  return (
    <footer className="border-t border-fd-border bg-fd-background">
      <div className="mx-auto flex w-full max-w-6xl flex-col gap-3 px-4 py-6 text-sm text-fd-muted-foreground sm:flex-row sm:items-center sm:justify-between sm:px-6">
        <p>{`© ${year} ValorBrain · ${copy.note}`}</p>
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
          <a className="hover:text-fd-primary" href={WHATSAPP_URL}>
            WhatsApp {WHATSAPP_DISPLAY}
          </a>
        </nav>
      </div>
    </footer>
  );
}
