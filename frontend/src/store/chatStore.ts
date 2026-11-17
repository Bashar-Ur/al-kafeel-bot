import { create } from 'zustand';

import {
  apiDeleteConversation,
  apiGetConversation,
  apiListConversations,
  apiRenameConversation,
  apiSubmitFeedback,
  streamChat,
} from '../api/client';
import type { ConversationSummary, FeedbackRating, UIMessage } from '../api/types';
import { translate } from '../i18n/useT';
import { useAuthStore } from './authStore';
import { toast } from './toastStore';

const GUEST_STORAGE_KEY = 'kafeel-guest-messages';

function loadGuestMessages(): UIMessage[] {
  try {
    const raw = sessionStorage.getItem(GUEST_STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw) as UIMessage[];
    return Array.isArray(parsed) ? parsed.map((m) => ({ ...m, streaming: false })) : [];
  } catch {
    return [];
  }
}

function saveGuestMessages(messages: UIMessage[]): void {
  try {
    sessionStorage.setItem(GUEST_STORAGE_KEY, JSON.stringify(messages));
  } catch {
    // Ignore storage quota errors
  }
}

interface ChatState {
  conversations: ConversationSummary[];
  activeConversationId: number | null;
  messages: UIMessage[];
  guestMessages: UIMessage[];
  loadingConversations: boolean;
  loadingMessages: boolean;
  isStreaming: boolean;
  abortController: AbortController | null;

  fetchConversations: () => Promise<void>;
  selectConversation: (id: number) => Promise<void>;
  startNewChat: () => void;
  sendMessage: (question: string, opts?: { regenerate?: boolean }) => Promise<void>;
  stopStreaming: () => void;
  regenerateLast: () => Promise<void>;
  renameConversation: (id: number, title: string) => Promise<void>;
  deleteConversation: (id: number) => Promise<void>;
  rateMessage: (localId: string, rating: FeedbackRating) => Promise<void>;
  resetUserState: () => void;
}

let localCounter = 1;
const makeLocalId = () => `msg-${Date.now()}-${localCounter++}`;

export const useChatStore = create<ChatState>()((set, get) => ({
  conversations: [],
  activeConversationId: null,
  messages: [],
  guestMessages: loadGuestMessages(),
  loadingConversations: false,
  loadingMessages: false,
  isStreaming: false,
  abortController: null,

  fetchConversations: async () => {
    if (useAuthStore.getState().mode !== 'user') return;
    set({ loadingConversations: true });
    try {
      const list = await apiListConversations();
      set({ conversations: list, loadingConversations: false });
    } catch (err) {
      set({ loadingConversations: false });
      toast.error((err as Error).message || translate('genericError'));
    }
  },

  selectConversation: async (id: number) => {
    get().stopStreaming();
    set({ activeConversationId: id, loadingMessages: true });
    try {
      const detail = await apiGetConversation(id);
      const mapped: UIMessage[] = detail.messages.map((m) => ({
        localId: `db-${m.id}`,
        dbId: m.id,
        role: m.role,
        content: m.content,
        sources: m.sources ?? [],
        created_at: m.created_at,
      }));
      set({ messages: mapped, loadingMessages: false });
    } catch (err) {
      set({ loadingMessages: false });
      toast.error((err as Error).message || translate('conversationNotFound'));
    }
  },

  startNewChat: () => {
    get().stopStreaming();
    const mode = useAuthStore.getState().mode;
    if (mode === 'guest') {
      saveGuestMessages([]);
      set({ guestMessages: [], activeConversationId: null });
    } else {
      set({ messages: [], activeConversationId: null });
    }
  },

  stopStreaming: () => {
    const ctrl = get().abortController;
    if (ctrl) {
      ctrl.abort();
    }
  },

  sendMessage: async (rawQuestion: string, opts?: { regenerate?: boolean }) => {
    const question = rawQuestion.trim();
    if (!question || get().isStreaming) return;

    const authState = useAuthStore.getState();
    const isGuest = authState.mode !== 'user';
    const isRegenerate = Boolean(opts?.regenerate);

    const currentList = isGuest ? [...get().guestMessages] : [...get().messages];

    // Build history for guest mode BEFORE appending the new turn
    const historyForGuest = currentList
      .filter((m) => m.content.trim().length > 0 && !m.error)
      .slice(-6)
      .map((m) => ({ role: m.role, content: m.content }));

    const userLocalId = makeLocalId();
    const asstLocalId = makeLocalId();

    const nextMessages: UIMessage[] = isRegenerate
      ? [
          ...currentList,
          {
            localId: asstLocalId,
            role: 'assistant',
            content: '',
            sources: [],
            streaming: true,
          },
        ]
      : [
          ...currentList,
          {
            localId: userLocalId,
            role: 'user',
            content: question,
            created_at: new Date().toISOString(),
          },
          {
            localId: asstLocalId,
            role: 'assistant',
            content: '',
            sources: [],
            streaming: true,
          },
        ];

    const controller = new AbortController();

    if (isGuest) {
      saveGuestMessages(nextMessages);
      set({
        guestMessages: nextMessages,
        isStreaming: true,
        abortController: controller,
      });
    } else {
      set({
        messages: nextMessages,
        isStreaming: true,
        abortController: controller,
      });
    }

    const updateList = (updater: (list: UIMessage[]) => UIMessage[]) => {
      if (isGuest) {
        const updated = updater(get().guestMessages);
        saveGuestMessages(updated);
        set({ guestMessages: updated });
      } else {
        set({ messages: updater(get().messages) });
      }
    };

    try {
      await streamChat({
        mode: isGuest ? 'guest' : 'user',
        question,
        history: isGuest ? historyForGuest : undefined,
        conversationId: isGuest ? null : get().activeConversationId,
        regenerate: !isGuest && isRegenerate,
        signal: controller.signal,
        onToken: (token) => {
          updateList((list) =>
            list.map((m) => (m.localId === asstLocalId ? { ...m, content: m.content + token } : m)),
          );
        },
        onSources: (payload) => {
          updateList((list) =>
            list.map((m) => {
              if (m.localId === asstLocalId) {
                return {
                  ...m,
                  dbId: payload.assistant_message_id ?? m.dbId,
                  sources: payload.sources ?? [],
                  streaming: false,
                };
              }
              if (!isRegenerate && m.localId === userLocalId && payload.user_message_id) {
                return { ...m, dbId: payload.user_message_id };
              }
              return m;
            }),
          );

          if (!isGuest && payload.conversation_id) {
            const convId = payload.conversation_id;
            const title = payload.title || question.slice(0, 60);
            const nowIso = new Date().toISOString();
            const existing = get().conversations;
            const found = existing.find((c) => c.id === convId);
            const updatedConvs: ConversationSummary[] = found
              ? [
                  { ...found, title, updated_at: nowIso },
                  ...existing.filter((c) => c.id !== convId),
                ]
              : [
                  {
                    id: convId,
                    user_id: authState.user?.id ?? 0,
                    title,
                    created_at: nowIso,
                    updated_at: nowIso,
                  },
                  ...existing,
                ];
            set({
              activeConversationId: convId,
              conversations: updatedConvs,
            });
          }
        },
      });

      // Ensure streaming flag is cleared when stream ends
      updateList((list) =>
        list.map((m) => (m.localId === asstLocalId ? { ...m, streaming: false } : m)),
      );
      set({ isStreaming: false, abortController: null });
    } catch (err) {
      if ((err as Error)?.name === 'AbortError') {
        updateList((list) =>
          list.map((m) =>
            m.localId === asstLocalId
              ? {
                  ...m,
                  streaming: false,
                  stopped: true,
                  content: m.content || translate('stopped'),
                }
              : m,
          ),
        );
        set({ isStreaming: false, abortController: null });
        return;
      }

      const errMsg = (err as Error).message || translate('answerFailed');
      toast.error(errMsg);
      updateList((list) =>
        list.map((m) =>
          m.localId === asstLocalId
            ? {
                ...m,
                streaming: false,
                error: true,
                content: m.content || errMsg,
              }
            : m,
        ),
      );
      set({ isStreaming: false, abortController: null });
    }
  },

  regenerateLast: async () => {
    if (get().isStreaming) return;
    const isGuest = useAuthStore.getState().mode !== 'user';
    const current = isGuest ? [...get().guestMessages] : [...get().messages];
    if (current.length === 0) return;

    // Remove trailing assistant message(s) and find the last user message
    while (current.length > 0 && current[current.length - 1].role === 'assistant') {
      current.pop();
    }
    const lastUser = current[current.length - 1];
    if (!lastUser || lastUser.role !== 'user') return;

    if (isGuest) {
      // For guest mode, remove the last user message too because sendMessage will re-append it
      const withoutLastUser = current.slice(0, -1);
      saveGuestMessages(withoutLastUser);
      set({ guestMessages: withoutLastUser });
      await get().sendMessage(lastUser.content);
    } else {
      // For registered mode, keep the last user message in UI and pass regenerate: true
      set({ messages: current });
      await get().sendMessage(lastUser.content, { regenerate: true });
    }
  },

  renameConversation: async (id: number, title: string) => {
    const trimmed = title.trim();
    if (!trimmed) return;
    try {
      const updated = await apiRenameConversation(id, trimmed);
      set({
        conversations: get().conversations.map((c) => (c.id === id ? updated : c)),
      });
      toast.success(translate('renamed'));
    } catch (err) {
      toast.error((err as Error).message || translate('genericError'));
    }
  },

  deleteConversation: async (id: number) => {
    try {
      await apiDeleteConversation(id);
      const isCurrent = get().activeConversationId === id;
      set({
        conversations: get().conversations.filter((c) => c.id !== id),
        ...(isCurrent ? { activeConversationId: null, messages: [] } : {}),
      });
      toast.success(translate('deleted'));
    } catch (err) {
      toast.error((err as Error).message || translate('genericError'));
    }
  },

  rateMessage: async (localId: string, rating: FeedbackRating) => {
    const isGuest = useAuthStore.getState().mode !== 'user';
    if (isGuest) {
      set({
        guestMessages: get().guestMessages.map((m) =>
          m.localId === localId ? { ...m, feedback: rating } : m,
        ),
      });
      toast.info(translate('feedbackThanks'));
      return;
    }

    const target = get().messages.find((m) => m.localId === localId);
    if (!target) return;

    set({
      messages: get().messages.map((m) => (m.localId === localId ? { ...m, feedback: rating } : m)),
    });

    if (target.dbId) {
      try {
        await apiSubmitFeedback(target.dbId, rating);
        toast.success(translate('feedbackThanks'));
      } catch (err) {
        toast.error((err as Error).message || translate('genericError'));
      }
    }
  },

  resetUserState: () => {
    get().stopStreaming();
    set({
      conversations: [],
      activeConversationId: null,
      messages: [],
      isStreaming: false,
      abortController: null,
    });
  },
}));
