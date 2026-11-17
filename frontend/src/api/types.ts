/** Shared API and domain TypeScript types for Al-Kafeel Bot frontend. */

export interface User {
  id: number;
  full_name: string;
  email: string;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  user: User;
}

export interface SourceItem {
  id: string;
  question: string;
  category: string;
}

export type FeedbackRating = 'up' | 'down';

export interface UIMessage {
  /** Local client key or database message ID string. */
  localId: string;
  /** Database ID when persisted in registered mode. */
  dbId?: number;
  role: 'user' | 'assistant';
  content: string;
  sources?: SourceItem[];
  created_at?: string;
  streaming?: boolean;
  stopped?: boolean;
  error?: boolean;
  feedback?: FeedbackRating;
}

export interface ConversationSummary {
  id: number;
  user_id: number;
  title: string;
  created_at: string;
  updated_at: string;
}

export interface StoredMessage {
  id: number;
  conversation_id: number;
  role: 'user' | 'assistant';
  content: string;
  sources: SourceItem[] | null;
  created_at: string;
}

export interface ConversationDetail extends ConversationSummary {
  messages: StoredMessage[];
}

export interface SSETokenEvent {
  type: 'token';
  content: string;
}

export interface SSESourcesEvent {
  type: 'sources';
  sources: SourceItem[];
  conversation_id?: number;
  title?: string;
  user_message_id?: number;
  assistant_message_id?: number;
}
