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
    <div className="shrink-0 border-t border-neutral-200 bg-white px-3 py-3 dark:border-[#262626] dark:bg-[#111111] sm:px-6">
      <div className="mx-auto max-w-3xl">
        <div className="focus-within:ring-accent/30 flex items-end gap-2 rounded-2xl border border-neutral-300 bg-neutral-50 px-3 py-2 focus-within:border-accent focus-within:ring-2 dark:border-[#262626] dark:bg-[#171717] dark:focus-within:border-accent">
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
            className="max-h-40 flex-1 resize-none bg-transparent py-1 text-sm font-normal text-neutral-900 placeholder-neutral-500 focus:outline-none dark:text-[#F5F5F5] dark:placeholder-[#A3A3A3]"
          />

          {isStreaming ? (
            <button
              type="button"
              onClick={stopStreaming}
              aria-label={t('stop')}
              title={t('stop')}
              className="inline-flex h-9 items-center gap-1.5 rounded-xl bg-red-600 px-3 text-xs font-medium text-white transition hover:bg-red-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-red-500"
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
              className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-accent-strong text-white transition hover:brightness-95 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:cursor-not-allowed disabled:opacity-40"
            >
              <IconSend className="h-4 w-4" />
            </button>
          )}
        </div>

        <p className="mt-1.5 text-center text-[11px] text-neutral-500 dark:text-[#A3A3A3]">
          {t('disclaimer')}
        </p>
      </div>
    </div>
  );
}
