import { useT } from '../i18n/useT';
import { useChatStore } from '../store/chatStore';
import { isDarkTheme, useUIStore } from '../store/uiStore';
import { IconMoon, IconPlus, IconSidebar, IconSun } from './Icons';

export function Header() {
  const t = useT();
  const sidebarOpen = useUIStore((s) => s.sidebarOpen);
  const toggleSidebar = useUIStore((s) => s.toggleSidebar);
  const toggleLang = useUIStore((s) => s.toggleLang);
  const theme = useUIStore((s) => s.theme);
  const toggleTheme = useUIStore((s) => s.toggleTheme);
  const startNewChat = useChatStore((s) => s.startNewChat);

  const dark = isDarkTheme(theme);

  return (
    <header className="sticky top-0 z-20 flex h-14 shrink-0 items-center justify-between border-b border-slate-200/80 bg-white/85 px-3 backdrop-blur dark:border-slate-800 dark:bg-slate-900/85 sm:px-5">
      <div className="flex items-center gap-2">
        <button
          type="button"
          onClick={toggleSidebar}
          aria-label={sidebarOpen ? t('closeSidebar') : t('openSidebar')}
          title={sidebarOpen ? t('closeSidebar') : t('openSidebar')}
          className="rounded-lg p-2 text-slate-600 transition hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
        >
          <IconSidebar className="h-5 w-5" />
        </button>

        <div className="flex items-center gap-2">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-emerald-600 text-sm font-bold text-white shadow-sm">
            ك
          </div>
          <div>
            <h1 className="text-sm font-bold leading-tight text-slate-900 dark:text-slate-100 sm:text-base">
              {t('appName')}
            </h1>
            <p className="hidden text-xs text-slate-500 dark:text-slate-400 sm:block">
              {t('appTagline')}
            </p>
          </div>
        </div>
      </div>

      <div className="flex items-center gap-1.5 sm:gap-2">
        <button
          type="button"
          onClick={startNewChat}
          aria-label={t('newChat')}
          title={t('newChat')}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 transition hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700"
        >
          <IconPlus className="h-4 w-4" />
          <span className="hidden sm:inline">{t('newChat')}</span>
        </button>

        <button
          type="button"
          onClick={toggleLang}
          aria-label={t('switchLanguageLabel')}
          className="rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-semibold text-slate-700 transition hover:bg-slate-100 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
        >
          {t('switchLanguage')}
        </button>

        <button
          type="button"
          onClick={toggleTheme}
          aria-label={dark ? t('lightMode') : t('darkMode')}
          title={dark ? t('lightMode') : t('darkMode')}
          className="rounded-lg p-2 text-slate-600 transition hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
        >
          {dark ? <IconSun className="h-5 w-5 text-amber-400" /> : <IconMoon className="h-5 w-5" />}
        </button>
      </div>
    </header>
  );
}
