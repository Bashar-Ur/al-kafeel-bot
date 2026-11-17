/** HTTP and SSE API client with automatic JWT refresh on 401. */

import { translate } from '../i18n/useT';
import { useAuthStore } from '../store/authStore';
import { useBackendStore } from '../store/backendStore';
import { toast } from '../store/toastStore';
import type {
  ConversationDetail,
  ConversationSummary,
  FeedbackRating,
  SSESourcesEvent,
  TokenResponse,
  User,
} from './types';

const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined) || '/api';

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

let refreshPromise: Promise<string | null> | null = null;

async function extractErrorMessage(res: Response): Promise<string> {
  try {
    const body = (await res.json()) as { detail?: unknown };
    if (typeof body?.detail === 'string') return body.detail;
    if (Array.isArray(body?.detail) && body.detail.length > 0) {
      const first = body.detail[0] as { msg?: string };
      if (first?.msg) return first.msg;
    }
  } catch {
    // Non-JSON response body
  }
  return `${translate('genericError')} (HTTP ${res.status})`;
}

/** Attempt to refresh the access token using the stored refresh token. */
export async function tryRefreshToken(): Promise<string | null> {
  if (refreshPromise) return refreshPromise;

  const { refreshToken, setSession, logout } = useAuthStore.getState();
  if (!refreshToken) return null;

  refreshPromise = (async () => {
    try {
      const res = await fetch(`${API_BASE}/auth/refresh`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ refresh_token: refreshToken }),
      });
      if (!res.ok) {
        logout();
        toast.error(translate('sessionExpired'));
        return null;
      }
      const data = (await res.json()) as TokenResponse;
      setSession(data);
      return data.access_token;
    } catch {
      return null;
    } finally {
      refreshPromise = null;
    }
  })();

  return refreshPromise;
}

/** Perform an authenticated or public JSON request with automatic 401 token refresh. */
export async function apiRequest<T>(
  path: string,
  options: RequestInit = {},
  auth = true,
): Promise<T> {
  const { accessToken } = useAuthStore.getState();
  const headers = new Headers(options.headers || {});
  if (!headers.has('Content-Type') && options.body) {
    headers.set('Content-Type', 'application/json');
  }
  if (auth && accessToken) {
    headers.set('Authorization', `Bearer ${accessToken}`);
  }

  let res: Response;
  try {
    res = await fetch(`${API_BASE}${path}`, { ...options, headers });
    useBackendStore.getState().setOnline(true);
  } catch {
    useBackendStore.getState().setOnline(false);
    throw new ApiError(0, translate('networkError'));
  }

  if (res.status === 401 && auth && useAuthStore.getState().refreshToken) {
    const newAccess = await tryRefreshToken();
    if (newAccess) {
      headers.set('Authorization', `Bearer ${newAccess}`);
      res = await fetch(`${API_BASE}${path}`, { ...options, headers });
    }
  }

  if (!res.ok) {
    const msg = await extractErrorMessage(res);
    throw new ApiError(res.status, msg);
  }

  return (await res.json()) as T;
}

export async function checkHealth(): Promise<boolean> {
  try {
    const res = await fetch(`${API_BASE}/health`, { method: 'GET' });
    return res.ok;
  } catch {
    return false;
  }
}

// ---------------------------------------------------------------------------
// Auth API
// ---------------------------------------------------------------------------

export function apiRegister(full_name: string, email: string, password: string) {
  return apiRequest<TokenResponse>(
    '/auth/register',
    {
      method: 'POST',
      body: JSON.stringify({ full_name, email, password }),
    },
    false,
  );
}

export function apiLogin(email: string, password: string) {
  return apiRequest<TokenResponse>(
    '/auth/login',
    {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    },
    false,
  );
}

export function apiGetMe() {
  return apiRequest<User>('/auth/me', { method: 'GET' }, true);
}

// ---------------------------------------------------------------------------
// Conversations & Feedback API
// ---------------------------------------------------------------------------

export function apiListConversations() {
  return apiRequest<ConversationSummary[]>('/conversations', { method: 'GET' }, true);
}

export function apiGetConversation(id: number) {
  return apiRequest<ConversationDetail>(`/conversations/${id}`, { method: 'GET' }, true);
}

export function apiRenameConversation(id: number, title: string) {
  return apiRequest<ConversationSummary>(
    `/conversations/${id}`,
    {
      method: 'PATCH',
      body: JSON.stringify({ title }),
    },
    true,
  );
}

export function apiDeleteConversation(id: number) {
  return apiRequest<{ id: number; deleted: boolean }>(
    `/conversations/${id}`,
    { method: 'DELETE' },
    true,
  );
}

export function apiSubmitFeedback(message_id: number, rating: FeedbackRating, comment?: string) {
  return apiRequest<{ id: number; message_id: number; rating: FeedbackRating }>(
    '/feedback',
    {
      method: 'POST',
      body: JSON.stringify({ message_id, rating, comment }),
    },
    true,
  );
}

// ---------------------------------------------------------------------------
// SSE Chat Streaming (Guest & Authenticated)
// ---------------------------------------------------------------------------

export interface StreamChatOptions {
  mode: 'guest' | 'user';
  question: string;
  history?: Array<{ role: 'user' | 'assistant'; content: string }>;
  conversationId?: number | null;
  regenerate?: boolean;
  signal: AbortSignal;
  onToken: (token: string) => void;
  onSources: (payload: SSESourcesEvent) => void;
}

export async function streamChat(opts: StreamChatOptions): Promise<void> {
  const endpoint = opts.mode === 'guest' ? '/chat/guest' : '/chat';
  const body =
    opts.mode === 'guest'
      ? { question: opts.question, history: opts.history ?? [] }
      : {
          question: opts.question,
          conversation_id: opts.conversationId ?? null,
          regenerate: Boolean(opts.regenerate),
        };

  const makeFetch = async (token: string | null) => {
    const headers: Record<string, string> = {
      'Content-Type': 'application/json',
      Accept: 'text/event-stream',
    };
    if (opts.mode === 'user' && token) {
      headers.Authorization = `Bearer ${token}`;
    }
    return fetch(`${API_BASE}${endpoint}`, {
      method: 'POST',
      headers,
      body: JSON.stringify(body),
      signal: opts.signal,
    });
  };

  let res: Response;
  try {
    res = await makeFetch(useAuthStore.getState().accessToken);
    useBackendStore.getState().setOnline(true);
  } catch (err) {
    if ((err as Error)?.name === 'AbortError') throw err;
    useBackendStore.getState().setOnline(false);
    throw new ApiError(0, translate('networkError'));
  }

  if (res.status === 401 && opts.mode === 'user' && useAuthStore.getState().refreshToken) {
    const refreshed = await tryRefreshToken();
    if (refreshed) {
      res = await makeFetch(refreshed);
    }
  }

  if (!res.ok || !res.body) {
    const msg = await extractErrorMessage(res);
    throw new ApiError(res.status, msg);
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder('utf-8');
  let buffer = '';

  const processEventBlock = (block: string) => {
    if (!block.trim()) return;
    let eventName = 'message';
    let dataLine = '';
    for (const line of block.split('\n')) {
      if (line.startsWith('event:')) {
        eventName = line.slice(6).trim();
      } else if (line.startsWith('data:')) {
        dataLine += line.slice(5).trim();
      }
    }
    if (!dataLine) return;
    try {
      const parsed = JSON.parse(dataLine) as {
        type?: string;
        content?: string;
        sources?: SSESourcesEvent['sources'];
        conversation_id?: number;
        title?: string;
        user_message_id?: number;
        assistant_message_id?: number;
      };
      if (eventName === 'token' || parsed.type === 'token') {
        if (parsed.content) opts.onToken(parsed.content);
      } else if (eventName === 'sources' || parsed.type === 'sources') {
        opts.onSources({
          type: 'sources',
          sources: parsed.sources ?? [],
          conversation_id: parsed.conversation_id,
          title: parsed.title,
          user_message_id: parsed.user_message_id,
          assistant_message_id: parsed.assistant_message_id,
        });
      }
    } catch {
      // Ignore malformed chunk
    }
  };

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const parts = buffer.split('\n\n');
    buffer = parts.pop() ?? '';
    for (const part of parts) {
      processEventBlock(part);
    }
  }

  if (buffer.trim()) {
    processEventBlock(buffer);
  }
}
