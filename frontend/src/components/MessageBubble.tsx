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
          className="max-w-[85%] whitespace-pre-wrap rounded-2xl rounded-ee-sm bg-accent-strong px-4 py-2.5 text-sm leading-relaxed text-white sm:max-w-[75%]"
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
        className="border-accent/40 mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-xl border bg-accent-soft text-xs font-semibold text-accent-strong dark:text-accent"
      >
        ك
      </div>

      <div className="min-w-0 flex-1">
        <div
          dir="auto"
          className={`prose prose-sm prose-neutral max-w-none rounded-2xl border px-4 py-3 leading-relaxed dark:prose-invert ${
            message.error
              ? 'border-red-300 bg-red-50 text-red-900 dark:border-red-900 dark:bg-red-950/40 dark:text-red-200'
              : 'border-neutral-200 bg-white text-neutral-900 dark:border-[#262626] dark:bg-[#141414] dark:text-[#F5F5F5]'
          }`}
        >
          {message.content ? (
            <ReactMarkdown remarkPlugins={[remarkGfm]}>{message.content}</ReactMarkdown>
          ) : message.streaming ? (
            <span className="inline-flex items-center gap-1.5 text-xs text-neutral-500 dark:text-[#A3A3A3]">
              <span className="h-2 w-2 rounded-full bg-accent" />
              {t('thinking')}
            </span>
          ) : null}

          {message.streaming && message.content && (
            <span
              aria-hidden="true"
              className="ms-1 inline-block h-4 w-1.5 animate-blink bg-accent-strong align-middle dark:bg-accent"
            />
          )}
        </div>

        {/* Assistant Actions + Collapsible Sources */}
        {!message.streaming && message.content && (
          <div className="mt-1.5 flex flex-wrap items-center gap-1 text-xs text-neutral-600 dark:text-[#A3A3A3]">
            <button
              type="button"
              onClick={() => void handleCopy()}
              aria-label={copied ? t('copied') : t('copy')}
              title={copied ? t('copied') : t('copy')}
              className="inline-flex items-center gap-1 rounded-lg px-2 py-1 transition hover:bg-accent-soft hover:text-accent-strong focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-accent dark:hover:text-[#F5F5F5]"
            >
              {copied ? (
                <>
                  <IconCheck className="h-3.5 w-3.5 text-accent-strong dark:text-accent" />
                  <span className="text-accent-strong dark:text-accent">{t('copied')}</span>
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
              className={`rounded-lg p-1.5 transition hover:bg-accent-soft focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-accent ${
                message.feedback === 'up'
                  ? 'bg-accent-soft text-accent-strong dark:text-accent'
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
              className={`rounded-lg p-1.5 transition hover:bg-accent-soft focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-accent ${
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
                className="inline-flex items-center gap-1 rounded-lg px-2 py-1 transition hover:bg-accent-soft hover:text-accent-strong focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-accent dark:hover:text-[#F5F5F5]"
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
                className="inline-flex items-center gap-1 rounded-lg border border-accent bg-accent-soft px-2.5 py-0.5 font-medium text-accent-strong transition hover:brightness-95 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-accent dark:text-[#F5F5F5]"
              >
                <IconBook className="h-3.5 w-3.5 text-accent-strong dark:text-accent" />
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
            className="mt-2 rounded-xl border border-neutral-200 bg-neutral-100 p-3 text-xs text-neutral-800 dark:border-[#262626] dark:bg-[#111111] dark:text-[#F5F5F5]"
          >
            <ul className="space-y-1.5">
              {sources.map((src) => (
                <li key={src.id} className="flex flex-wrap items-baseline gap-1.5">
                  <span className="border-accent/40 rounded border bg-accent-soft px-1.5 py-0.5 text-[11px] font-semibold text-accent-strong dark:text-accent">
                    {src.id}
                  </span>
                  <span className="font-semibold text-neutral-900 dark:text-[#F5F5F5]">
                    [{src.category}]
                  </span>
                  <span className="text-neutral-700 dark:text-[#A3A3A3]">{src.question}</span>
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </div>
  );
}
