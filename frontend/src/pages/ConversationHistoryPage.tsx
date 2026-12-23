import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, History, Loader2, MessageSquare, Search, Trash2 } from 'lucide-react';
import { apiClient } from '../api/client';
import { useApp } from '../context/AppContext';
import type { ConversationSummary } from '../types';

export const ConversationHistoryPage: React.FC = () => {
  const { user, t } = useApp();
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [filter, setFilter] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!user) {
      setLoading(false);
      return;
    }
    apiClient
      .listConversations()
      .then(setConversations)
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load history'))
      .finally(() => setLoading(false));
  }, [user]);

  const handleDelete = async (id: string) => {
    try {
      await apiClient.deleteConversation(id);
      setConversations((prev) => prev.filter((c) => c.id !== id));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Delete failed');
    }
  };

  if (!user) {
    return (
      <div className="rounded-3xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 p-10 text-center space-y-3">
        <History className="w-10 h-10 mx-auto text-sky-600" />
        <h2 className="text-lg font-bold">
          {t('Sign in to view your saved conversations', 'Connectez-vous pour voir votre historique', 'سجل الدخول لعرض سجل محادثاتك')}
        </h2>
        <Link
          to="/auth"
          className="inline-flex px-4 py-2 rounded-xl bg-sky-600 text-white text-xs font-bold"
        >
          {t('Sign In', 'Connexion', 'تسجيل الدخول')}
        </Link>
      </div>
    );
  }

  const filtered = conversations.filter(
    (c) =>
      c.title.toLowerCase().includes(filter.toLowerCase()) ||
      c.last_message_preview.toLowerCase().includes(filter.toLowerCase())
  );

  return (
    <div className="space-y-6 animate-fade-in">
      <div className="rounded-3xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 p-6 shadow-sm space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-2xl font-extrabold text-slate-900 dark:text-white flex items-center gap-2.5">
              <History className="w-6 h-6 text-sky-600 dark:text-teal-400" />
              {t('Saved Conversation History', 'Historique des Conversations', 'سجل المحادثات المحفوظة')}
            </h1>
            <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
              {t(
                'Resume any previous pharmaceutical inquiry with full multi-turn memory and verified source citations intact.',
                'Reprenez vos discussions précédentes avec le contexte complet et les sources citées.',
                'استكمل أي محادثة سابقة مع الاحتفاظ بالسياق الكامل والمراجع الدوائية.'
              )}
            </p>
          </div>

          <Link
            to="/assistant"
            className="px-4 py-2 rounded-xl bg-gradient-to-r from-sky-600 to-teal-500 text-white text-xs font-bold"
          >
            {t('New Inquiry', 'Nouvelle Question', 'استفسار جديد')}
          </Link>
        </div>

        <div className="relative">
          <Search className="w-4 h-4 text-slate-400 absolute start-3.5 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
            placeholder={t('Filter conversations...', 'Filtrer les discussions...', 'البحث في السجل...')}
            className="w-full ps-10 pe-4 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 text-xs"
          />
        </div>
      </div>

      {error && (
        <div className="rounded-xl bg-rose-50 border border-rose-200 p-3 text-xs text-rose-700">
          {error}
        </div>
      )}

      {loading ? (
        <div className="py-16 flex items-center justify-center gap-2 text-xs text-slate-500">
          <Loader2 className="w-4 h-4 animate-spin" /> Loading conversations...
        </div>
      ) : filtered.length === 0 ? (
        <div className="rounded-3xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 p-12 text-center text-xs text-slate-500">
          {t(
            'No saved conversations yet. Start a query in the AI Assistant.',
            'Aucune conversation enregistrée pour le moment.',
            'لا توجد محادثات محفوظة بعد.'
          )}
        </div>
      ) : (
        <div className="space-y-3">
          {filtered.map((conv) => (
            <div
              key={conv.id}
              className="rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 p-5 flex flex-wrap items-center justify-between gap-4 hover:border-sky-400 transition"
            >
              <div className="space-y-1 max-w-2xl">
                <div className="flex items-center gap-2">
                  <MessageSquare className="w-4 h-4 text-sky-600 dark:text-teal-400" />
                  <h3 className="font-bold text-sm text-slate-900 dark:text-white">{conv.title}</h3>
                  <span className="px-2 py-0.5 rounded-full text-[10px] font-bold uppercase bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300">
                    {conv.language}
                  </span>
                  <span className="text-[11px] text-slate-400">
                    {conv.message_count} messages
                  </span>
                </div>
                <p className="text-xs text-slate-500 dark:text-slate-400 line-clamp-1">
                  {conv.last_message_preview}
                </p>
                <p className="text-[11px] text-slate-400">
                  Updated: {new Date(conv.updated_at).toLocaleString()}
                </p>
              </div>

              <div className="flex items-center gap-2">
                <Link
                  to={`/assistant/${conv.id}`}
                  className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-sky-600 hover:bg-sky-700 text-white text-xs font-semibold transition"
                >
                  {t('Continue Discussion', 'Continuer', 'متابعة المحادثة')}
                  <ArrowRight className="w-3.5 h-3.5 rtl:rotate-180" />
                </Link>
                <button
                  type="button"
                  onClick={() => handleDelete(conv.id)}
                  className="p-2 rounded-xl text-slate-400 hover:text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-950/40 transition"
                  title="Delete conversation"
                >
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
