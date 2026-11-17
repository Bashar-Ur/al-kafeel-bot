import { suggestions } from '../i18n/translations';
import { useT } from '../i18n/useT';
import { useChatStore } from '../store/chatStore';
import { useUIStore } from '../store/uiStore';

export function EmptyState() {
  const t = useT();
  const lang = useUIStore((s) => s.lang);
  const sendMessage = useChatStore((s) => s.sendMessage);

  const items = suggestions[lang];

  return (
    <div className="mx-auto flex max-w-2xl flex-col items-center justify-center px-4 py-10 text-center sm:py-16">
      <div className="mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-emerald-600 text-2xl font-bold text-white shadow-md">
        ك
      </div>
      <h2 className="text-xl font-bold text-slate-900 dark:text-slate-100 sm:text-2xl">
        {t('welcomeTitle')}
      </h2>
      <p className="mt-2 max-w-lg text-sm leading-relaxed text-slate-600 dark:text-slate-400">
        {t('welcomeBody')}
      </p>

      <div
        aria-label={t('suggestionsLabel')}
        className="mt-8 grid w-full grid-cols-1 gap-2.5 sm:grid-cols-2"
      >
        {items.map((prompt) => (
          <button
            key={prompt}
            type="button"
            dir="auto"
            onClick={() => void sendMessage(prompt)}
            className="shadow-2xs rounded-xl border border-slate-200 bg-white px-4 py-3 text-start text-xs font-medium text-slate-700 transition hover:border-emerald-400 hover:bg-emerald-50/40 focus:outline-none focus:ring-2 focus:ring-emerald-500 dark:border-slate-800 dark:bg-slate-800/80 dark:text-slate-200 dark:hover:border-emerald-600 dark:hover:bg-slate-800 sm:text-sm"
          >
            {prompt}
          </button>
        ))}
      </div>
    </div>
  );
}
