import { create } from 'zustand';

import { checkHealth } from '../api/client';

interface BackendState {
  /** ``null`` until the first health check finishes. */
  online: boolean | null;
  checking: boolean;
  setOnline: (online: boolean) => void;
  check: () => Promise<boolean>;
}

export const useBackendStore = create<BackendState>()((set) => ({
  online: null,
  checking: false,
  setOnline: (online) => set({ online }),
  check: async () => {
    set({ checking: true });
    const ok = await checkHealth();
    set({ online: ok, checking: false });
    return ok;
  },
}));
