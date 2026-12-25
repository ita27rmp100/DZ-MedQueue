import { Languages } from 'lucide-react';
import { useI18n } from '../../hooks/useI18n.js';

export function LanguageSwitch({ dark = false }) {
  const { language, languages, setLanguage, t } = useI18n();

  return (
    <div
      role="group"
      aria-label={t('common.language')}
      className={`inline-flex items-center rounded-md border p-0.5 ${
        dark ? 'border-white/15 bg-white/5' : 'border-line bg-canvas'
      }`}
    >
      <Languages
        className={`mx-1.5 h-3.5 w-3.5 ${dark ? 'text-teal-200' : 'text-ink-subtle'}`}
      />
      {languages.map((option) => {
        const active = language === option.code;
        return (
          <button
            key={option.code}
            type="button"
            onClick={() => setLanguage(option.code)}
            aria-pressed={active}
            className={`rounded px-2 py-1 text-[11px] font-semibold transition-colors ${
              active
                ? dark
                  ? 'bg-white text-navy-900'
                  : 'bg-white text-navy-900 shadow-card'
                : dark
                  ? 'text-white/70 hover:text-white'
                  : 'text-ink-muted hover:text-navy-900'
            }`}
          >
            {option.code.toUpperCase()}
          </button>
        );
      })}
    </div>
  );
}
