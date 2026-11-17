import { useEffect } from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';

import { apiGetMe } from './api/client';
import { ToastContainer } from './components/ToastContainer';
import { ChatPage } from './pages/ChatPage';
import { LoginPage } from './pages/LoginPage';
import { RegisterPage } from './pages/RegisterPage';
import { useAuthStore } from './store/authStore';
import { useBackendStore } from './store/backendStore';
import { applyDocumentSettings, useUIStore } from './store/uiStore';

export function App() {
  const lang = useUIStore((s) => s.lang);
  const theme = useUIStore((s) => s.theme);
  const mode = useAuthStore((s) => s.mode);
  const accessToken = useAuthStore((s) => s.accessToken);
  const setUser = useAuthStore((s) => s.setUser);
  const checkBackend = useBackendStore((s) => s.check);

  useEffect(() => {
    applyDocumentSettings(lang, theme);
  }, [lang, theme]);

  useEffect(() => {
    void checkBackend();
  }, [checkBackend]);

  useEffect(() => {
    if (mode === 'user' && accessToken) {
      void apiGetMe()
        .then((u) => setUser(u))
        .catch(() => {
          // Handled by apiRequest / token refresh
        });
    }
  }, [mode, accessToken, setUser]);

  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<ChatPage />} />
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
      <ToastContainer />
    </BrowserRouter>
  );
}
