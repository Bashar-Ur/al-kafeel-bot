import { create } from 'zustand';
import { persist } from 'zustand/middleware';

import type { TokenResponse, User } from '../api/types';

/** ``guest`` = stateless chat, ``user`` = authenticated, ``null`` = not chosen yet. */
export type AuthMode = 'guest' | 'user' | null;

interface AuthState {
  mode: AuthMode;
  user: User | null;
  accessToken: string | null;
  refreshToken: string | null;
  setSession: (tokens: TokenResponse) => void;
  setUser: (user: User) => void;
  continueAsGuest: () => void;
  logout: () => void;
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set) => ({
      mode: null,
      user: null,
      accessToken: null,
      refreshToken: null,
      setSession: (tokens) =>
        set({
          mode: 'user',
          user: tokens.user,
          accessToken: tokens.access_token,
          refreshToken: tokens.refresh_token,
        }),
      setUser: (user) => set({ user }),
      continueAsGuest: () =>
        set({ mode: 'guest', user: null, accessToken: null, refreshToken: null }),
      logout: () => set({ mode: null, user: null, accessToken: null, refreshToken: null }),
    }),
    { name: 'kafeel-auth' },
  ),
);
