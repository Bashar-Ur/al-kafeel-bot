import { useToastStore } from '../store/toastStore';

export function ToastContainer() {
  const toasts = useToastStore((s) => s.toasts);
  const dismiss = useToastStore((s) => s.dismiss);

  if (toasts.length === 0) return null;

  return (
    <div
      role="status"
      aria-live="polite"
      className="fixed bottom-20 end-4 z-50 flex max-w-sm flex-col gap-2"
    >
      {toasts.map((item) => {
        const tone =
          item.kind === 'error'
            ? 'border-red-300 bg-red-50 text-red-900 dark:border-red-800 dark:bg-red-950/90 dark:text-red-100'
            : item.kind === 'success'
              ? 'border-green-300 bg-green-50 text-green-900 dark:border-green-800 dark:bg-green-950/90 dark:text-green-100'
              : 'border-neutral-300 bg-white text-neutral-800 dark:border-[#262626] dark:bg-[#171717] dark:text-[#F5F5F5]';
        return (
          <div
            key={item.id}
            className={`flex items-center justify-between gap-3 rounded-xl border px-4 py-3 text-sm ${tone}`}
          >
            <span>{item.message}</span>
            <button
              type="button"
              onClick={() => dismiss(item.id)}
              aria-label="Dismiss notification"
              className="rounded p-1 opacity-70 hover:opacity-100"
            >
              ✕
            </button>
          </div>
        );
      })}
    </div>
  );
}
