import { useT } from '../i18n/useT';
import { useBackendStore } from '../store/backendStore';
import { IconAlert, IconRefresh } from './Icons';

export function BackendBanner() {
  const t = useT();
  const online = useBackendStore((s) => s.online);
  const checking = useBackendStore((s) => s.checking);
  const check = useBackendStore((s) => s.check);

  if (online !== false) return null;

  return (
    <div
      role="alert"
      className="border-b border-red-200 bg-red-50/95 px-4 py-2.5 text-sm text-red-900 dark:border-red-900/60 dark:bg-red-950/70 dark:text-red-100"
    >
      <div className="mx-auto flex max-w-3xl flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <IconAlert className="h-4 w-4 shrink-0 text-red-600 dark:text-red-400" />
          <div>
            <span className="font-semibold">{t('backendDown')} — </span>
            <span>{t('backendDownBody')}</span>
          </div>
        </div>
        <button
          type="button"
          disabled={checking}
          onClick={() => void check()}
          className="inline-flex items-center gap-1.5 rounded-lg bg-red-600 px-3 py-1 text-xs font-medium text-white transition hover:bg-red-700 disabled:opacity-50"
        >
          <IconRefresh className={`h-3.5 w-3.5 ${checking ? 'animate-spin' : ''}`} />
          {t('retry')}
        </button>
      </div>
    </div>
  );
}
