import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';

import { useT } from '../i18n/useT';
import { useAuthStore } from '../store/authStore';
import { useChatStore } from '../store/chatStore';
import { useUIStore } from '../store/uiStore';
import { IconCheck, IconEdit, IconLogout, IconPlus, IconTrash } from './Icons';

export function Sidebar() {
  const t = useT();
  const navigate = useNavigate();

  const sidebarOpen = useUIStore((s) => s.sidebarOpen);
  const setSidebarOpen = useUIStore((s) => s.setSidebarOpen);

  const mode = useAuthStore((s) => s.mode);
  const user = useAuthStore((s) => s.user);
  const logout = useAuthStore((s) => s.logout);

  const conversations = useChatStore((s) => s.conversations);
  const activeConversationId = useChatStore((s) => s.activeConversationId);
  const loadingConversations = useChatStore((s) => s.loadingConversations);
  const selectConversation = useChatStore((s) => s.selectConversation);
  const startNewChat = useChatStore((s) => s.startNewChat);
  const renameConversation = useChatStore((s) => s.renameConversation);
  const deleteConversation = useChatStore((s) => s.deleteConversation);
  const resetUserState = useChatStore((s) => s.resetUserState);

  const [editingId, setEditingId] = useState<number | null>(null);
  const [editTitle, setEditTitle] = useState('');
  const [confirmDeleteId, setConfirmDeleteId] = useState<number | null>(null);

  const closeOnMobile = () => {
    if (typeof window !== 'undefined' && window.innerWidth < 768) {
      setSidebarOpen(false);
    }
  };

  const handleNewChat = () => {
    startNewChat();
    closeOnMobile();
  };

  const handleSelectConversation = async (id: number) => {
    await selectConversation(id);
    closeOnMobile();
  };

  const handleStartRename = (id: number, currentTitle: string) => {
    setConfirmDeleteId(null);
    setEditingId(id);
    setEditTitle(currentTitle);
  };

  const handleSaveRename = async (id: number) => {
    if (editTitle.trim()) {
      await renameConversation(id, editTitle.trim());
    }
    setEditingId(null);
  };

  const handleConfirmDelete = async (id: number) => {
    await deleteConversation(id);
    setConfirmDeleteId(null);
  };

  const handleLogout = () => {
    resetUserState();
    logout();
    navigate('/login');
  };

  return (
    <>
      {/* Mobile backdrop */}
      {sidebarOpen && (
        <div
          aria-hidden="true"
          onClick={() => setSidebarOpen(false)}
          className="backdrop-blur-xs fixed inset-0 z-30 bg-slate-950/40 md:hidden"
        />
      )}

      <aside
        aria-label={t('history')}
        className={`fixed inset-y-0 start-0 z-40 flex w-72 shrink-0 flex-col border-e border-slate-200 bg-slate-50 transition-all duration-200 dark:border-slate-800 dark:bg-slate-900 md:static ${
          sidebarOpen ? 'translate-x-0' : 'hidden md:hidden'
        }`}
      >
        {/* Top New Chat Button */}
        <div className="p-3">
          <button
            type="button"
            onClick={handleNewChat}
            className="shadow-xs flex w-full items-center justify-center gap-2 rounded-xl bg-emerald-600 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-emerald-700 focus:outline-none focus:ring-2 focus:ring-emerald-500"
          >
            <IconPlus className="h-4 w-4" />
            <span>{t('newChat')}</span>
          </button>
        </div>

        {/* Content: Registered History vs Guest Prompt */}
        <div className="flex-1 overflow-y-auto px-3 py-2">
          {mode === 'user' ? (
            <div>
              <h2 className="mb-2 px-2 text-xs font-semibold uppercase tracking-wide text-slate-400 dark:text-slate-500">
                {t('history')}
              </h2>

              {loadingConversations ? (
                <div className="space-y-2 px-2 py-3">
                  {[1, 2, 3].map((n) => (
                    <div
                      key={n}
                      className="h-9 animate-pulse rounded-lg bg-slate-200/70 dark:bg-slate-800"
                    />
                  ))}
                </div>
              ) : conversations.length === 0 ? (
                <p className="px-2 py-6 text-center text-xs text-slate-500 dark:text-slate-400">
                  {t('noConversations')}
                </p>
              ) : (
                <ul className="space-y-1">
                  {conversations.map((conv) => {
                    const active = conv.id === activeConversationId;
                    const isEditing = editingId === conv.id;
                    const isDeleting = confirmDeleteId === conv.id;

                    return (
                      <li key={conv.id}>
                        <div
                          className={`group flex items-center justify-between gap-1 rounded-xl px-2.5 py-2 text-sm transition ${
                            active
                              ? 'bg-emerald-50 font-medium text-emerald-900 dark:bg-emerald-950/60 dark:text-emerald-200'
                              : 'text-slate-700 hover:bg-slate-200/60 dark:text-slate-300 dark:hover:bg-slate-800/70'
                          }`}
                        >
                          {isEditing ? (
                            <div className="flex w-full items-center gap-1">
                              <input
                                type="text"
                                value={editTitle}
                                onChange={(e) => setEditTitle(e.target.value)}
                                onKeyDown={(e) => {
                                  if (e.key === 'Enter') void handleSaveRename(conv.id);
                                  if (e.key === 'Escape') setEditingId(null);
                                }}
                                autoFocus
                                aria-label={t('rename')}
                                className="w-full rounded-lg border border-emerald-500 bg-white px-2 py-1 text-xs text-slate-900 focus:outline-none dark:bg-slate-800 dark:text-slate-100"
                              />
                              <button
                                type="button"
                                onClick={() => void handleSaveRename(conv.id)}
                                aria-label={t('save')}
                                title={t('save')}
                                className="rounded p-1 text-emerald-600 hover:bg-emerald-100 dark:text-emerald-400 dark:hover:bg-slate-700"
                              >
                                <IconCheck className="h-4 w-4" />
                              </button>
                            </div>
                          ) : isDeleting ? (
                            <div className="flex w-full items-center justify-between gap-2 text-xs">
                              <span className="truncate font-medium text-red-600 dark:text-red-400">
                                {t('deleteTitle')}
                              </span>
                              <div className="flex shrink-0 items-center gap-1">
                                <button
                                  type="button"
                                  onClick={() => void handleConfirmDelete(conv.id)}
                                  className="rounded bg-red-600 px-2 py-0.5 text-white hover:bg-red-700"
                                >
                                  {t('delete')}
                                </button>
                                <button
                                  type="button"
                                  onClick={() => setConfirmDeleteId(null)}
                                  className="rounded bg-slate-200 px-2 py-0.5 text-slate-700 hover:bg-slate-300 dark:bg-slate-700 dark:text-slate-200"
                                >
                                  {t('cancel')}
                                </button>
                              </div>
                            </div>
                          ) : (
                            <>
                              <button
                                type="button"
                                onClick={() => void handleSelectConversation(conv.id)}
                                dir="auto"
                                className="flex-1 truncate text-start"
                              >
                                {conv.title}
                              </button>

                              <div className="flex shrink-0 items-center gap-0.5 opacity-80 transition group-hover:opacity-100 md:opacity-0 md:focus-within:opacity-100">
                                <button
                                  type="button"
                                  onClick={() => handleStartRename(conv.id, conv.title)}
                                  aria-label={t('rename')}
                                  title={t('rename')}
                                  className="rounded p-1 text-slate-500 hover:bg-slate-200 hover:text-slate-800 dark:text-slate-400 dark:hover:bg-slate-700 dark:hover:text-slate-100"
                                >
                                  <IconEdit className="h-3.5 w-3.5" />
                                </button>
                                <button
                                  type="button"
                                  onClick={() => {
                                    setEditingId(null);
                                    setConfirmDeleteId(conv.id);
                                  }}
                                  aria-label={t('delete')}
                                  title={t('delete')}
                                  className="rounded p-1 text-slate-500 hover:bg-red-100 hover:text-red-600 dark:text-slate-400 dark:hover:bg-red-950/60 dark:hover:text-red-400"
                                >
                                  <IconTrash className="h-3.5 w-3.5" />
                                </button>
                              </div>
                            </>
                          )}
                        </div>
                      </li>
                    );
                  })}
                </ul>
              )}
            </div>
          ) : (
            <div className="shadow-2xs mt-4 rounded-2xl border border-slate-200/90 bg-white p-4 dark:border-slate-800 dark:bg-slate-800/60">
              <h2 className="text-sm font-bold text-slate-900 dark:text-slate-100">
                {t('guestSidebarTitle')}
              </h2>
              <p className="mt-1.5 text-xs leading-relaxed text-slate-600 dark:text-slate-300">
                {t('guestSidebarBody')}
              </p>
              <div className="mt-4 flex flex-col gap-2">
                <Link
                  to="/login"
                  onClick={closeOnMobile}
                  className="rounded-xl bg-emerald-600 px-3 py-2 text-center text-xs font-semibold text-white transition hover:bg-emerald-700"
                >
                  {t('login')}
                </Link>
                <Link
                  to="/register"
                  onClick={closeOnMobile}
                  className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-center text-xs font-semibold text-slate-700 transition hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700"
                >
                  {t('register')}
                </Link>
              </div>
            </div>
          )}
        </div>

        {/* Footer: Logged-in user profile + Logout */}
        {mode === 'user' && user && (
          <div className="border-t border-slate-200 p-3 dark:border-slate-800">
            <div className="flex items-center justify-between gap-2">
              <div className="min-w-0">
                <p className="truncate text-xs font-semibold text-slate-900 dark:text-slate-100">
                  {user.full_name}
                </p>
                <p className="truncate text-[11px] text-slate-500 dark:text-slate-400">
                  {user.email}
                </p>
              </div>
              <button
                type="button"
                onClick={handleLogout}
                aria-label={t('logout')}
                title={t('logout')}
                className="rounded-lg p-2 text-slate-500 transition hover:bg-red-50 hover:text-red-600 dark:text-slate-400 dark:hover:bg-red-950/60 dark:hover:text-red-400"
              >
                <IconLogout className="h-4 w-4" />
              </button>
            </div>
          </div>
        )}
      </aside>
    </>
  );
}
