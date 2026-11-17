import { useEffect, useRef } from 'react';
import { Link } from 'react-router-dom';

import { BackendBanner } from '../components/BackendBanner';
import { ChatInput } from '../components/ChatInput';
import { EmptyState } from '../components/EmptyState';
import { Header } from '../components/Header';
import { MessageBubble } from '../components/MessageBubble';
import { Sidebar } from '../components/Sidebar';
import { useT } from '../i18n/useT';
import { useAuthStore } from '../store/authStore';
import { useChatStore } from '../store/chatStore';

export function ChatPage() {
  const t = useT();
  const mode = useAuthStore((s) => s.mode);
  const userMessages = useChatStore((s) => s.messages);
  const guestMessages = useChatStore((s) => s.guestMessages);
  const loadingMessages = useChatStore((s) => s.loadingMessages);
  const fetchConversations = useChatStore((s) => s.fetchConversations);

  const isGuest = mode !== 'user';
  const activeMessages = isGuest ? guestMessages : userMessages;

  const bottomRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (mode === 'user') {
      void fetchConversations();
    }
  }, [mode, fetchConversations]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' });
  }, [activeMessages]);

  const lastAssistantIdx = (() => {
    for (let i = activeMessages.length - 1; i >= 0; i -= 1) {
      if (activeMessages[i].role === 'assistant') return i;
    }
    return -1;
  })();

  return (
    <div className="flex h-dvh w-full overflow-hidden bg-slate-50 text-slate-900 dark:bg-slate-950 dark:text-slate-100">
      <Sidebar />

      <div className="flex min-w-0 flex-1 flex-col">
        <Header />
        <BackendBanner />

        {/* Guest Mode Banner */}
        {isGuest && (
          <div
            role="status"
            className="flex flex-wrap items-center justify-center gap-2 border-b border-amber-200/80 bg-amber-50/90 px-4 py-1.5 text-center text-xs font-medium text-amber-900 dark:border-amber-900/50 dark:bg-amber-950/60 dark:text-amber-200"
          >
            <span>{t('guestBanner')}</span>
            <Link
              to="/login"
              className="underline decoration-amber-600 underline-offset-2 hover:text-amber-700 dark:hover:text-amber-100"
            >
              {t('login')}
            </Link>
          </div>
        )}

        {/* Main Scrollable Chat Area */}
        <main id="chat-main" className="flex-1 overflow-y-auto px-3 py-4 sm:px-6">
          <div className="mx-auto max-w-3xl">
            {loadingMessages ? (
              <div className="space-y-4 py-8">
                {[1, 2].map((n) => (
                  <div
                    key={n}
                    className="h-20 animate-pulse rounded-2xl bg-slate-200/70 dark:bg-slate-800"
                  />
                ))}
              </div>
            ) : activeMessages.length === 0 ? (
              <EmptyState />
            ) : (
              <div>
                {activeMessages.map((msg, idx) => (
                  <MessageBubble
                    key={msg.localId}
                    message={msg}
                    isLastAssistant={idx === lastAssistantIdx}
                  />
                ))}
                <div ref={bottomRef} />
              </div>
            )}
          </div>
        </main>

        <ChatInput />
      </div>
    </div>
  );
}
