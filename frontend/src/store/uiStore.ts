import { create } from 'zustand';
import { persist } from 'zustand/middleware';

import type { Lang } from '../i18n/translations';

export type Theme = 'light' | 'dark' | 'system';

interface UIState {
  lang: Lang;
  theme: Theme;
  sidebarOpen: boolean;
  setLang: (lang: Lang) => void;
  toggleLang: () => void;
  setTheme: (theme: Theme) => void;
  toggleTheme: () => void;
  setSidebarOpen: (open: boolean) => void;
  toggleSidebar: () => void;
}

const isDesktop = () => typeof window !== 'undefined' && window.innerWidth >= 768;

export function prefersDark(): boolean {
  return typeof window !== 'undefined' && window.matchMedia('(prefers-color-scheme: dark)').matches;
}

export function isDarkTheme(theme: Theme): boolean {
  return theme === 'dark' || (theme === 'system' && prefersDark());
}

/** Apply language direction and theme class to <html>. */
export function applyDocumentSettings(lang: Lang, theme: Theme): void {
  const root = document.documentElement;
  root.lang = lang;
  root.dir = lang === 'ar' ? 'rtl' : 'ltr';
  root.classList.toggle('dark', isDarkTheme(theme));
}

export const useUIStore = create<UIState>()(
  persist(
    (set, get) => ({
      lang: 'ar',
      theme: 'system',
      sidebarOpen: isDesktop(),
      setLang: (lang) => set({ lang }),
      toggleLang: () => set({ lang: get().lang === 'ar' ? 'en' : 'ar' }),
      setTheme: (theme) => set({ theme }),
      toggleTheme: () => set({ theme: isDarkTheme(get().theme) ? 'light' : 'dark' }),
      setSidebarOpen: (sidebarOpen) => set({ sidebarOpen }),
      toggleSidebar: () => set({ sidebarOpen: !get().sidebarOpen }),
    }),
    {
      name: 'kafeel-ui',
      partialize: (s) => ({ lang: s.lang, theme: s.theme }),
    },
  ),
);
