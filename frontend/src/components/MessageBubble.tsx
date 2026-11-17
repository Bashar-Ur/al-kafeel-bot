import { useState } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';

import type { UIMessage } from '../api/types';
import { useT } from '../i18n/useT';
import { useChatStore } from '../store/chatStore';
import {
  IconBook,
  IconCheck,
  IconChevronDown,
  IconCopy,
  IconRefresh,
  IconThumbDown,
  IconThumbUp,
} from './Icons';

interface MessageBubbleProps {
  message: UIMessage;
  isLastAssistant: boolean;
}

export function MessageBubble({ message, isLastAssistant }: MessageBubbleProps) {
  const t = useT();
  const isStreaming = useChatStore((s) => s.isStreaming);
  const regenerateLast = useChatStore((s) => s.regenerateLast);
  const rateMessage = useChatStore((s) => s.rateMessage);

  const [copied, setCopied] = useState(false);
  const [sourcesOpen, setSourcesOpen] = useState(false);

  const isUser = message.role === 'user';
  const sources = message.sources ?? [];

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(message.content);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2000);
    } catch {
      // Clipboard unavailable
    }
  };

  if (isUser) {
    return (
      <div className="flex justify-end py-2">
        <div
          dir="auto"
          className="shadow-2xs max-w-[85%] whitespace-pre-wrap rounded-2xl rounded-ee-sm bg-emerald-600 px-4 py-2.5 text-sm leading-relaxed text-white sm:max-w-[75%]"
        >
          {message.content}
        </div>
      </div>
    );
  }

  return (
    <div className="flex items-start gap-3 py-3">
      <div
        aria-hidden="true"
        className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-emerald-600/10 text-xs font-bold text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-300"
      >
        ك
      </div>

      <div className="min-w-0 flex-1">
        <div
          dir="auto"
          className={`prose prose-sm prose-slate max-w-none rounded-2xl border px-4 py-3 leading-relaxed dark:prose-invert ${
            message.error
              ? 'border-red-200 bg-red-50/70 text-red-900 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-200'
              : 'shadow-2xs border-slate-200/80 bg-white text-slate-800 dark:border-slate-800 dark:bg-slate-800/80 dark:text-slate-100'
          }`}
        >
          {message.content ? (
            <ReactMarkdown remarkPlugins={[remarkGfm]}>{message.content}</ReactMarkdown>
          ) : message.streaming ? (
            <span className="inline-flex items-center gap-1.5 text-xs text-slate-400">
              <span className="h-2 w-2 animate-ping rounded-full bg-emerald-500" />
              {t('thinking')}
            </span>
          ) : null}

          {message.streaming && message.content && (
            <span
              aria-hidden="true"
              className="ms-1 inline-block h-4 w-1.5 animate-blink bg-emerald-600 align-middle dark:bg-emerald-400"
            />
          )}
        </div>

        {/* Assistant Actions + Collapsible Sources */}
        {!message.streaming && message.content && (
          <div className="mt-1.5 flex flex-wrap items-center gap-1 text-xs text-slate-500 dark:text-slate-400">
            <button
              type="button"
              onClick={() => void handleCopy()}
              aria-label={copied ? t('copied') : t('copy')}
              title={copied ? t('copied') : t('copy')}
              className="inline-flex items-center gap-1 rounded-lg px-2 py-1 transition hover:bg-slate-100 hover:text-slate-800 dark:hover:bg-slate-800 dark:hover:text-slate-200"
            >
              {copied ? (
                <>
                  <IconCheck className="h-3.5 w-3.5 text-emerald-600 dark:text-emerald-400" />
                  <span className="text-emerald-600 dark:text-emerald-400">{t('copied')}</span>
                </>
              ) : (
                <IconCopy className="h-3.5 w-3.5" />
              )}
            </button>

            <button
              type="button"
              onClick={() => void rateMessage(message.localId, 'up')}
              aria-label={t('thumbsUp')}
              title={t('thumbsUp')}
              aria-pressed={message.feedback === 'up'}
              className={`rounded-lg p-1.5 transition hover:bg-slate-100 dark:hover:bg-slate-800 ${
                message.feedback === 'up'
                  ? 'bg-emerald-50 text-emerald-600 dark:bg-emerald-950/60 dark:text-emerald-400'
                  : ''
              }`}
            >
              <IconThumbUp className="h-3.5 w-3.5" />
            </button>

            <button
              type="button"
              onClick={() => void rateMessage(message.localId, 'down')}
              aria-label={t('thumbsDown')}
              title={t('thumbsDown')}
              aria-pressed={message.feedback === 'down'}
              className={`rounded-lg p-1.5 transition hover:bg-slate-100 dark:hover:bg-slate-800 ${
                message.feedback === 'down'
                  ? 'bg-red-50 text-red-600 dark:bg-red-950/60 dark:text-red-400'
                  : ''
              }`}
            >
              <IconThumbDown className="h-3.5 w-3.5" />
            </button>

            {isLastAssistant && !isStreaming && (
              <button
                type="button"
                onClick={() => void regenerateLast()}
                aria-label={t('regenerate')}
                title={t('regenerate')}
                className="inline-flex items-center gap-1 rounded-lg px-2 py-1 transition hover:bg-slate-100 hover:text-slate-800 dark:hover:bg-slate-800 dark:hover:text-slate-200"
              >
                <IconRefresh className="h-3.5 w-3.5" />
                <span className="hidden sm:inline">{t('regenerate')}</span>
              </button>
            )}

            {sources.length > 0 && (
              <button
                type="button"
                onClick={() => setSourcesOpen((v) => !v)}
                aria-expanded={sourcesOpen}
                className="inline-flex items-center gap-1 rounded-lg border border-emerald-200 bg-emerald-50/70 px-2.5 py-0.5 font-medium text-emerald-800 transition hover:bg-emerald-100 dark:border-emerald-900/60 dark:bg-emerald-950/50 dark:text-emerald-300"
              >
                <IconBook className="h-3.5 w-3.5" />
                <span>
                  {t('sources')} ({sources.length})
                </span>
                <IconChevronDown
                  className={`h-3.5 w-3.5 transition-transform ${sourcesOpen ? 'rotate-180' : ''}`}
                />
              </button>
            )}
          </div>
        )}

        {/* Collapsible Sources Panel */}
        {sourcesOpen && sources.length > 0 && (
          <div
            dir="auto"
            className="mt-2 rounded-xl border border-slate-200 bg-slate-50/90 p-3 text-xs text-slate-700 dark:border-slate-800 dark:bg-slate-900/70 dark:text-slate-300"
          >
            <ul className="space-y-1.5">
              {sources.map((src) => (
                <li key={src.id} className="flex flex-wrap items-baseline gap-1.5">
                  <span className="rounded bg-emerald-100 px-1.5 py-0.5 font-mono text-[11px] font-semibold text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300">
                    {src.id}
                  </span>
                  <span className="font-semibold text-slate-800 dark:text-slate-200">
                    [{src.category}]
                  </span>
                  <span>{src.question}</span>
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </div>
  );
}
