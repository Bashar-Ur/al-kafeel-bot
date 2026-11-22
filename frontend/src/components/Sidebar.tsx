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
          className="fixed inset-0 z-30 bg-black/60 md:hidden"
        />
      )}

      <aside
        aria-label={t('history')}
        className={`fixed inset-y-0 start-0 z-40 flex w-72 shrink-0 flex-col border-e border-neutral-200 bg-neutral-100 dark:border-[#262626] dark:bg-[#111111] md:static ${
          sidebarOpen ? 'translate-x-0' : 'hidden md:hidden'
        }`}
      >
        {/* Top New Chat Button */}
        <div className="p-3">
          <button
            type="button"
            onClick={handleNewChat}
            className="flex w-full items-center justify-center gap-2 rounded-xl bg-accent-strong px-4 py-2.5 text-sm font-medium text-white transition hover:brightness-95 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            <IconPlus className="h-4 w-4" />
            <span>{t('newChat')}</span>
          </button>
        </div>

        {/* Content: Registered History vs Guest Prompt */}
        <div className="flex-1 overflow-y-auto px-3 py-2">
          {mode === 'user' ? (
            <div>
              <h2 className="mb-2 px-2 text-xs font-semibold uppercase tracking-wide text-neutral-500 dark:text-[#A3A3A3]">
                {t('history')}
              </h2>

              {loadingConversations ? (
                <div className="space-y-2 px-2 py-3">
                  {[1, 2, 3].map((n) => (
                    <div
                      key={n}
                      className="h-9 animate-pulse rounded-lg bg-neutral-200 dark:bg-[#171717]"
                    />
                  ))}
                </div>
              ) : conversations.length === 0 ? (
                <p className="px-2 py-6 text-center text-xs text-neutral-600 dark:text-[#A3A3A3]">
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
                          className={`group flex items-center justify-between gap-1 rounded-xl border px-2.5 py-2 text-sm transition ${
                            active
                              ? 'border-accent bg-accent-soft font-medium text-accent-strong dark:text-[#F5F5F5]'
                              : 'border-transparent text-neutral-800 hover:bg-accent-soft dark:text-[#F5F5F5]'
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
                                className="w-full rounded-lg border border-accent bg-white px-2 py-1 text-xs text-neutral-900 focus:outline-none dark:bg-[#171717] dark:text-[#F5F5F5]"
                              />
                              <button
                                type="button"
                                onClick={() => void handleSaveRename(conv.id)}
                                aria-label={t('save')}
                                title={t('save')}
                                className="rounded p-1 text-accent-strong hover:bg-accent-soft dark:text-accent"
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
                                  className="rounded border border-neutral-300 bg-white px-2 py-0.5 text-neutral-700 hover:bg-neutral-100 dark:border-[#262626] dark:bg-[#171717] dark:text-[#F5F5F5]"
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
                                className="flex-1 truncate text-start focus-visible:outline-none"
                              >
                                {conv.title}
                              </button>

                              <div className="flex shrink-0 items-center gap-0.5 opacity-80 transition group-hover:opacity-100 md:opacity-0 md:focus-within:opacity-100">
                                <button
                                  type="button"
                                  onClick={() => handleStartRename(conv.id, conv.title)}
                                  aria-label={t('rename')}
                                  title={t('rename')}
                                  className="rounded p-1 text-neutral-600 hover:bg-accent-soft hover:text-accent-strong focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-accent dark:text-[#A3A3A3] dark:hover:text-[#F5F5F5]"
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
                                  className="rounded p-1 text-neutral-600 hover:bg-red-100 hover:text-red-600 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-red-500 dark:text-[#A3A3A3] dark:hover:bg-red-950/60 dark:hover:text-red-400"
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
            <div className="mt-4 rounded-2xl border border-neutral-200 bg-white p-4 dark:border-[#262626] dark:bg-[#171717]">
              <h2 className="text-sm font-semibold text-neutral-900 dark:text-[#F5F5F5]">
                {t('guestSidebarTitle')}
              </h2>
              <p className="mt-1.5 text-xs leading-relaxed text-neutral-600 dark:text-[#A3A3A3]">
                {t('guestSidebarBody')}
              </p>
              <div className="mt-4 flex flex-col gap-2">
                <Link
                  to="/login"
                  onClick={closeOnMobile}
                  className="rounded-xl bg-accent-strong px-3 py-2 text-center text-xs font-medium text-white transition hover:brightness-95 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                >
                  {t('login')}
                </Link>
                <Link
                  to="/register"
                  onClick={closeOnMobile}
                  className="rounded-xl border border-neutral-300 bg-white px-3 py-2 text-center text-xs font-medium text-neutral-800 transition hover:border-accent hover:bg-accent-soft focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent dark:border-[#262626] dark:bg-[#111111] dark:text-[#F5F5F5]"
                >
                  {t('register')}
                </Link>
              </div>
            </div>
          )}
        </div>

        {/* Footer: Logged-in user profile + Logout */}
        {mode === 'user' && user && (
          <div className="border-t border-neutral-200 p-3 dark:border-[#262626]">
            <div className="flex items-center justify-between gap-2">
              <div className="min-w-0">
                <p className="truncate text-xs font-semibold text-neutral-900 dark:text-[#F5F5F5]">
                  {user.full_name}
                </p>
                <p className="truncate text-[11px] text-neutral-600 dark:text-[#A3A3A3]">
                  {user.email}
                </p>
              </div>
              <button
                type="button"
                onClick={handleLogout}
                aria-label={t('logout')}
                title={t('logout')}
                className="rounded-lg p-2 text-neutral-600 transition hover:bg-red-50 hover:text-red-600 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent dark:text-[#A3A3A3] dark:hover:bg-red-950/60 dark:hover:text-red-400"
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
