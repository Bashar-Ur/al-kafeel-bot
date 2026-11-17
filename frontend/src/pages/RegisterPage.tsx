import { type FormEvent, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';

import { apiRegister } from '../api/client';
import { IconMoon, IconSun } from '../components/Icons';
import { useT } from '../i18n/useT';
import { useAuthStore } from '../store/authStore';
import { toast } from '../store/toastStore';
import { isDarkTheme, useUIStore } from '../store/uiStore';

export function RegisterPage() {
  const t = useT();
  const navigate = useNavigate();

  const setSession = useAuthStore((s) => s.setSession);
  const continueAsGuest = useAuthStore((s) => s.continueAsGuest);
  const toggleLang = useUIStore((s) => s.toggleLang);
  const theme = useUIStore((s) => s.theme);
  const toggleTheme = useUIStore((s) => s.toggleTheme);

  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const dark = isDarkTheme(theme);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);

    if (fullName.trim().length < 2) {
      setError(t('nameTooShort'));
      return;
    }
    if (!email.includes('@')) {
      setError(t('invalidEmail'));
      return;
    }
    if (password.length < 8) {
      setError(t('passwordTooShort'));
      return;
    }
    if (password !== confirmPassword) {
      setError(t('passwordsMismatch'));
      return;
    }

    setSubmitting(true);
    try {
      const tokens = await apiRegister(fullName.trim(), email.trim(), password);
      setSession(tokens);
      navigate('/');
    } catch (err) {
      const msg = (err as Error).message || t('genericError');
      setError(msg);
      toast.error(msg);
    } finally {
      setSubmitting(false);
    }
  };

  const handleGuest = () => {
    continueAsGuest();
    navigate('/');
  };

  return (
    <div className="flex min-h-dvh flex-col bg-slate-50 px-4 py-6 text-slate-900 dark:bg-slate-950 dark:text-slate-100">
      <div className="mx-auto flex w-full max-w-md items-center justify-end gap-2">
        <button
          type="button"
          onClick={toggleLang}
          aria-label={t('switchLanguageLabel')}
          className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 transition hover:bg-slate-100 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-200"
        >
          {t('switchLanguage')}
        </button>
        <button
          type="button"
          onClick={toggleTheme}
          aria-label={dark ? t('lightMode') : t('darkMode')}
          className="rounded-lg border border-slate-200 bg-white p-2 text-slate-600 transition hover:bg-slate-100 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300"
        >
          {dark ? <IconSun className="h-4 w-4 text-amber-400" /> : <IconMoon className="h-4 w-4" />}
        </button>
      </div>

      <div className="mx-auto my-auto w-full max-w-md rounded-2xl border border-slate-200/90 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900 sm:p-8">
        <div className="mb-6 flex flex-col items-center text-center">
          <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-emerald-600 text-xl font-bold text-white shadow-sm">
            ك
          </div>
          <h1 className="text-xl font-bold">{t('registerTitle')}</h1>
          <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">{t('registerSubtitle')}</p>
        </div>

        {error && (
          <div
            role="alert"
            className="mb-4 rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs text-red-800 dark:border-red-900/60 dark:bg-red-950/60 dark:text-red-200"
          >
            {error}
          </div>
        )}

        <form onSubmit={(e) => void handleSubmit(e)} className="space-y-3.5">
          <div>
            <label htmlFor="reg-name" className="mb-1 block text-xs font-semibold">
              {t('fullName')}
            </label>
            <input
              id="reg-name"
              type="text"
              dir="auto"
              required
              autoComplete="name"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="w-full rounded-xl border border-slate-300 bg-slate-50 px-3.5 py-2.5 text-sm text-slate-900 focus:border-emerald-500 focus:bg-white focus:outline-none dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100"
            />
          </div>

          <div>
            <label htmlFor="reg-email" className="mb-1 block text-xs font-semibold">
              {t('email')}
            </label>
            <input
              id="reg-email"
              type="email"
              dir="ltr"
              required
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="student@alkafeel.edu.iq"
              className="w-full rounded-xl border border-slate-300 bg-slate-50 px-3.5 py-2.5 text-sm text-slate-900 focus:border-emerald-500 focus:bg-white focus:outline-none dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100"
            />
          </div>

          <div>
            <label htmlFor="reg-password" className="mb-1 block text-xs font-semibold">
              {t('password')}
            </label>
            <input
              id="reg-password"
              type="password"
              dir="ltr"
              required
              autoComplete="new-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full rounded-xl border border-slate-300 bg-slate-50 px-3.5 py-2.5 text-sm text-slate-900 focus:border-emerald-500 focus:bg-white focus:outline-none dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100"
            />
          </div>

          <div>
            <label htmlFor="reg-confirm" className="mb-1 block text-xs font-semibold">
              {t('confirmPassword')}
            </label>
            <input
              id="reg-confirm"
              type="password"
              dir="ltr"
              required
              autoComplete="new-password"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              className="w-full rounded-xl border border-slate-300 bg-slate-50 px-3.5 py-2.5 text-sm text-slate-900 focus:border-emerald-500 focus:bg-white focus:outline-none dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100"
            />
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="shadow-xs w-full rounded-xl bg-emerald-600 py-2.5 text-sm font-semibold text-white transition hover:bg-emerald-700 disabled:opacity-50"
          >
            {submitting ? t('loading') : t('register')}
          </button>
        </form>

        <div className="my-4 flex items-center gap-3 text-xs text-slate-400">
          <div className="h-px flex-1 bg-slate-200 dark:bg-slate-800" />
          <span>{t('or')}</span>
          <div className="h-px flex-1 bg-slate-200 dark:bg-slate-800" />
        </div>

        <button
          type="button"
          onClick={handleGuest}
          className="w-full rounded-xl border border-slate-300 bg-slate-50 py-2.5 text-sm font-semibold text-slate-700 transition hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700"
        >
          {t('continueAsGuest')}
        </button>

        <p className="mt-4 text-center text-xs text-slate-500 dark:text-slate-400">
          {t('haveAccount')}{' '}
          <Link
            to="/login"
            className="font-semibold text-emerald-600 hover:underline dark:text-emerald-400"
          >
            {t('login')}
          </Link>
        </p>
      </div>
    </div>
  );
}
