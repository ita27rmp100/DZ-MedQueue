import { useCallback, useEffect, useMemo, useState } from 'react';
import { I18nContext } from './i18nContext.js';
import { LANGUAGES, STORAGE_KEYS } from '../utils/constants.js';
import { translations } from '../i18n/translations.js';

function interpolate(template, params = {}) {
  return template.replace(/\{\{(\w+)\}\}/g, (match, key) =>
    params[key] !== undefined ? String(params[key]) : match,
  );
}

function resolveKey(dictionary, path) {
  return path
    .split('.')
    .reduce(
      (current, part) => (current && typeof current === 'object' ? current[part] : undefined),
      dictionary,
    );
}

export function I18nProvider({ children }) {
  const [language, setLanguageState] = useState(() => {
    try {
      const saved = window.localStorage.getItem(STORAGE_KEYS.LANGUAGE);
      return saved && translations[saved] ? saved : 'fr';
    } catch {
      return 'fr';
    }
  });

  useEffect(() => {
    const config = LANGUAGES[language] ?? LANGUAGES.fr;
    document.documentElement.lang = config.code;
    document.documentElement.dir = config.dir;
  }, [language]);

  const setLanguage = useCallback((next) => {
    if (!translations[next]) return;
    setLanguageState(next);
    try {
      window.localStorage.setItem(STORAGE_KEYS.LANGUAGE, next);
    } catch {
      // Storage may be unavailable in private browsing; UI still updates.
    }
  }, []);

  const value = useMemo(() => {
    const dictionary = translations[language] ?? translations.fr;
    const config = LANGUAGES[language] ?? LANGUAGES.fr;

    /** Translate a dotted key with optional {{param}} interpolation. */
    const t = (key, params) => {
      const raw = resolveKey(dictionary, key) ?? resolveKey(translations.fr, key) ?? key;
      return typeof raw === 'string' ? interpolate(raw, params) : key;
    };

    return {
      language,
      dir: config.dir,
      locale: config.locale,
      languages: Object.values(LANGUAGES),
      setLanguage,
      t,
    };
  }, [language, setLanguage]);

  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}
