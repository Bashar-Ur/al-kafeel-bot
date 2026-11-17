import { useCallback } from 'react';

import { useUIStore } from '../store/uiStore';
import { translations, type TKey } from './translations';

/** Returns a translator bound to the current UI language. */
export function useT(): (key: TKey) => string {
  const lang = useUIStore((s) => s.lang);
  return useCallback((key: TKey) => translations[lang][key] ?? key, [lang]);
}

/** Translate outside React (e.g. in API helpers and stores). */
export function translate(key: TKey): string {
  return translations[useUIStore.getState().lang][key] ?? key;
}
