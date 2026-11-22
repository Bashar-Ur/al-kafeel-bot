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
    <header className="sticky top-0 z-20 flex h-14 shrink-0 items-center justify-between border-b border-neutral-200 bg-white px-3 dark:border-[#262626] dark:bg-[#111111] sm:px-5">
      <div className="flex items-center gap-2">
        <button
          type="button"
          onClick={toggleSidebar}
          aria-label={sidebarOpen ? t('closeSidebar') : t('openSidebar')}
          title={sidebarOpen ? t('closeSidebar') : t('openSidebar')}
          className="rounded-lg p-2 text-neutral-600 transition hover:bg-accent-soft hover:text-accent-strong focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent dark:text-[#A3A3A3] dark:hover:text-[#F5F5F5]"
        >
          <IconSidebar className="h-5 w-5" />
        </button>

        <div className="flex items-center gap-2">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-accent-strong text-sm font-semibold text-white">
            ك
          </div>
          <div>
            <h1 className="text-sm font-semibold leading-tight text-neutral-900 dark:text-[#F5F5F5] sm:text-base">
              {t('appName')}
            </h1>
            <p className="hidden text-xs text-neutral-600 dark:text-[#A3A3A3] sm:block">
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
          className="inline-flex items-center gap-1.5 rounded-lg border border-neutral-300 bg-white px-2.5 py-1.5 text-xs font-medium text-neutral-800 transition hover:border-accent hover:bg-accent-soft focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent dark:border-[#262626] dark:bg-[#171717] dark:text-[#F5F5F5] dark:hover:border-accent"
        >
          <IconPlus className="h-4 w-4 text-accent-strong dark:text-accent" />
          <span className="hidden sm:inline">{t('newChat')}</span>
        </button>

        <button
          type="button"
          onClick={toggleLang}
          aria-label={t('switchLanguageLabel')}
          className="rounded-lg border border-neutral-300 bg-white px-2.5 py-1.5 text-xs font-medium text-neutral-800 transition hover:border-accent hover:bg-accent-soft focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent dark:border-[#262626] dark:bg-[#171717] dark:text-[#F5F5F5] dark:hover:border-accent"
        >
          {t('switchLanguage')}
        </button>

        <button
          type="button"
          onClick={toggleTheme}
          aria-label={dark ? t('lightMode') : t('darkMode')}
          title={dark ? t('lightMode') : t('darkMode')}
          className="rounded-lg p-2 text-neutral-600 transition hover:bg-accent-soft hover:text-accent-strong focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent dark:text-[#A3A3A3] dark:hover:text-[#F5F5F5]"
        >
          {dark ? (
            <IconSun className="h-5 w-5 text-accent" />
          ) : (
            <IconMoon className="h-5 w-5 text-neutral-700" />
          )}
        </button>
      </div>
    </header>
  );
}
