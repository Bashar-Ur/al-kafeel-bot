import { useT } from '../i18n/useT';

export function EmptyState() {
  const t = useT();

  return (
    <div className="mx-auto flex min-h-[60dvh] max-w-2xl flex-col items-center justify-center px-4 py-10 text-center sm:py-16">
      <div className="mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-accent-strong text-2xl font-semibold text-white">
        ك
      </div>
      <h2 className="text-xl font-semibold text-neutral-900 dark:text-[#F5F5F5] sm:text-2xl">
        {t('welcomeTitle')}
      </h2>
      <p className="mt-2 max-w-lg text-sm leading-relaxed text-neutral-600 dark:text-[#A3A3A3]">
        {t('welcomeBody')}
      </p>
    </div>
  );
}
