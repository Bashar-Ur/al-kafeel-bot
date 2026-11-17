import { useEffect, useRef, useState } from 'react';

import { useT } from '../i18n/useT';
import { useChatStore } from '../store/chatStore';
import { IconSend, IconStop } from './Icons';

export function ChatInput() {
  const t = useT();
  const isStreaming = useChatStore((s) => s.isStreaming);
  const sendMessage = useChatStore((s) => s.sendMessage);
  const stopStreaming = useChatStore((s) => s.stopStreaming);

  const [text, setText] = useState('');
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);

  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = 'auto';
    el.style.height = `${Math.min(el.scrollHeight, 160)}px`;
  }, [text]);

  const handleSubmit = async () => {
    const trimmed = text.trim();
    if (!trimmed || isStreaming) return;
    setText('');
    await sendMessage(trimmed);
  };

  return (
    <div className="shrink-0 border-t border-slate-200/80 bg-white/90 px-3 py-3 backdrop-blur dark:border-slate-800 dark:bg-slate-900/90 sm:px-6">
      <div className="mx-auto max-w-3xl">
        <div className="shadow-2xs flex items-end gap-2 rounded-2xl border border-slate-300 bg-slate-50 px-3 py-2 focus-within:border-emerald-500 focus-within:ring-2 focus-within:ring-emerald-500/20 dark:border-slate-700 dark:bg-slate-800">
          <textarea
            ref={textareaRef}
            rows={1}
            dir="auto"
            value={text}
            onChange={(e) => setText(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                void handleSubmit();
              }
            }}
            placeholder={t('inputPlaceholder')}
            aria-label={t('inputLabel')}
            maxLength={1500}
            className="max-h-40 flex-1 resize-none bg-transparent py-1 text-sm text-slate-900 placeholder-slate-400 focus:outline-none dark:text-slate-100 dark:placeholder-slate-500"
          />

          {isStreaming ? (
            <button
              type="button"
              onClick={stopStreaming}
              aria-label={t('stop')}
              title={t('stop')}
              className="inline-flex h-9 items-center gap-1.5 rounded-xl bg-red-600 px-3 text-xs font-semibold text-white transition hover:bg-red-700"
            >
              <IconStop className="h-4 w-4" />
              <span className="hidden sm:inline">{t('stop')}</span>
            </button>
          ) : (
            <button
              type="button"
              disabled={!text.trim()}
              onClick={() => void handleSubmit()}
              aria-label={t('send')}
              title={t('send')}
              className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-emerald-600 text-white transition hover:bg-emerald-700 disabled:cursor-not-allowed disabled:opacity-40"
            >
              <IconSend className="h-4 w-4" />
            </button>
          )}
        </div>

        <p className="mt-1.5 text-center text-[11px] text-slate-400 dark:text-slate-500">
          {t('disclaimer')}
        </p>
      </div>
    </div>
  );
}
