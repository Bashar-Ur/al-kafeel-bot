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
    <div className="flex min-h-dvh flex-col bg-neutral-50 px-4 py-6 text-neutral-900 dark:bg-[#000000] dark:text-[#F5F5F5]">
      <div className="mx-auto flex w-full max-w-md items-center justify-end gap-2">
        <button
          type="button"
          onClick={toggleLang}
          aria-label={t('switchLanguageLabel')}
          className="rounded-lg border border-neutral-300 bg-white px-3 py-1.5 text-xs font-medium text-neutral-800 transition hover:border-accent hover:bg-accent-soft focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent dark:border-[#262626] dark:bg-[#111111] dark:text-[#F5F5F5]"
        >
          {t('switchLanguage')}
        </button>
        <button
          type="button"
          onClick={toggleTheme}
          aria-label={dark ? t('lightMode') : t('darkMode')}
          className="rounded-lg border border-neutral-300 bg-white p-2 text-neutral-700 transition hover:border-accent hover:bg-accent-soft focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent dark:border-[#262626] dark:bg-[#111111] dark:text-[#F5F5F5]"
        >
          {dark ? (
            <IconSun className="h-4 w-4 text-accent" />
          ) : (
            <IconMoon className="h-4 w-4 text-neutral-700" />
          )}
        </button>
      </div>

      <div className="mx-auto my-auto w-full max-w-md rounded-2xl border border-neutral-200 bg-white p-6 dark:border-[#262626] dark:bg-[#111111] sm:p-8">
        <div className="mb-6 flex flex-col items-center text-center">
          <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-accent-strong text-xl font-semibold text-white">
            ك
          </div>
          <h1 className="text-xl font-semibold">{t('registerTitle')}</h1>
          <p className="mt-1 text-xs text-neutral-600 dark:text-[#A3A3A3]">
            {t('registerSubtitle')}
          </p>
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
            <label htmlFor="reg-name" className="mb-1 block text-xs font-medium">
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
              className="focus:ring-accent/30 w-full rounded-xl border border-neutral-300 bg-neutral-50 px-3.5 py-2.5 text-sm font-normal text-neutral-900 focus:border-accent focus:bg-white focus:outline-none focus:ring-2 dark:border-[#262626] dark:bg-[#171717] dark:text-[#F5F5F5] dark:focus:border-accent"
            />
          </div>

          <div>
            <label htmlFor="reg-email" className="mb-1 block text-xs font-medium">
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
              className="focus:ring-accent/30 w-full rounded-xl border border-neutral-300 bg-neutral-50 px-3.5 py-2.5 text-sm font-normal text-neutral-900 focus:border-accent focus:bg-white focus:outline-none focus:ring-2 dark:border-[#262626] dark:bg-[#171717] dark:text-[#F5F5F5] dark:focus:border-accent"
            />
          </div>

          <div>
            <label htmlFor="reg-password" className="mb-1 block text-xs font-medium">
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
              className="focus:ring-accent/30 w-full rounded-xl border border-neutral-300 bg-neutral-50 px-3.5 py-2.5 text-sm font-normal text-neutral-900 focus:border-accent focus:bg-white focus:outline-none focus:ring-2 dark:border-[#262626] dark:bg-[#171717] dark:text-[#F5F5F5] dark:focus:border-accent"
            />
          </div>

          <div>
            <label htmlFor="reg-confirm" className="mb-1 block text-xs font-medium">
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
              className="focus:ring-accent/30 w-full rounded-xl border border-neutral-300 bg-neutral-50 px-3.5 py-2.5 text-sm font-normal text-neutral-900 focus:border-accent focus:bg-white focus:outline-none focus:ring-2 dark:border-[#262626] dark:bg-[#171717] dark:text-[#F5F5F5] dark:focus:border-accent"
            />
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded-xl bg-accent-strong py-2.5 text-sm font-medium text-white transition hover:brightness-95 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
          >
            {submitting ? t('loading') : t('register')}
          </button>
        </form>

        <div className="my-4 flex items-center gap-3 text-xs text-neutral-500 dark:text-[#A3A3A3]">
          <div className="h-px flex-1 bg-neutral-200 dark:bg-[#262626]" />
          <span>{t('or')}</span>
          <div className="h-px flex-1 bg-neutral-200 dark:bg-[#262626]" />
        </div>

        <button
          type="button"
          onClick={handleGuest}
          className="w-full rounded-xl border border-neutral-300 bg-neutral-50 py-2.5 text-sm font-medium text-neutral-800 transition hover:border-accent hover:bg-accent-soft focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent dark:border-[#262626] dark:bg-[#171717] dark:text-[#F5F5F5]"
        >
          {t('continueAsGuest')}
        </button>

        <p className="mt-4 text-center text-xs text-neutral-600 dark:text-[#A3A3A3]">
          {t('haveAccount')}{' '}
          <Link
            to="/login"
            className="font-medium text-accent-strong hover:underline focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-accent dark:text-accent"
          >
            {t('login')}
          </Link>
        </p>
      </div>
    </div>
  );
}
