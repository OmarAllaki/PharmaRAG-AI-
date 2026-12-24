import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, History, Loader2, MessageSquare, Plus, Search, Trash2 } from 'lucide-react';
import { useApp } from '../context/AppContext';
import { apiClient } from '../services/api';
import type { ConversationSummary } from '../types';

export const ConversationHistoryPage: React.FC = () => {
  const { user, activateDemoSession, t } = useApp();
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [filter, setFilter] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let mounted = true;
    const load = async () => {
      try {
        if (!user) {
          await activateDemoSession('admin');
        }
        const list = await apiClient.listConversations();
        if (mounted) setConversations(list);
      } catch (err) {
        if (mounted) setError(err instanceof Error ? err.message : 'Failed to load chat history');
      } finally {
        if (mounted) setLoading(false);
      }
    };
    load();
    return () => {
      mounted = false;
    };
  }, [user]);

  const handleDelete = async (id: string) => {
    try {
      await apiClient.deleteConversation(id);
      setConversations((prev) => prev.filter((c) => c.id !== id));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not delete conversation');
    }
  };

  const filtered = conversations.filter(
    (c) =>
      c.title.toLowerCase().includes(filter.toLowerCase()) ||
      c.last_message_preview.toLowerCase().includes(filter.toLowerCase())
  );

  return (
    <div className="space-y-5">
      <div className="rounded-lg bg-white dark:bg-[#121215] border border-zinc-200 dark:border-zinc-800 p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-xl font-bold text-zinc-900 dark:text-zinc-100 flex items-center gap-2">
              <History className="w-5 h-5 text-teal-600" />
              <span>{t('Chat History', 'Historique des Conversations', 'سجل المحادثات')}</span>
            </h1>
            <p className="text-xs text-zinc-500 mt-0.5">
              {t(
                'Resume saved pharmaceutical RAG threads with full citation history.',
                'Reprenez vos discussions pharmaceutiques enregistrées avec toutes leurs sources.',
                'استكمل محادثاتك الدوائية المحفوظة مع كامل المصادر.'
              )}
            </p>
          </div>

          <Link
            to="/chat"
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-md bg-zinc-900 hover:bg-zinc-800 dark:bg-teal-600 dark:hover:bg-teal-500 text-white text-xs font-semibold transition-colors"
          >
            <Plus className="w-3.5 h-3.5" />
            <span>{t('New Chat', 'Nouveau Chat', 'محادثة جديدة')}</span>
          </Link>
        </div>

        <div className="relative">
          <Search className="w-4 h-4 text-zinc-400 absolute start-3.5 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
            placeholder={t('Search conversations...', 'Filtrer l’historique...', 'البحث في السجل...')}
            className="w-full ps-9 pe-4 py-2 rounded-md border border-zinc-200 dark:border-zinc-800 bg-[#FAFAFA] dark:bg-[#09090B] text-xs focus:outline-none focus:border-teal-600"
          />
        </div>
      </div>

      {error && (
        <div className="rounded-md bg-red-50 border border-red-200 p-3 text-xs text-red-700">
          {error}
        </div>
      )}

      {loading ? (
        <div className="py-16 flex items-center justify-center gap-2 text-xs text-zinc-500">
          <Loader2 className="w-4 h-4 animate-spin text-teal-600" />
          <span>{t('Loading...', 'Chargement...', 'جاري التحميل...')}</span>
        </div>
      ) : filtered.length === 0 ? (
        <div className="rounded-lg bg-white dark:bg-[#121215] border border-zinc-200 dark:border-zinc-800 p-12 text-center text-xs text-zinc-500">
          {t('No saved conversations yet.', 'Aucune conversation enregistrée.', 'لا توجد محادثات محفوظة.')}
        </div>
      ) : (
        <div className="space-y-2.5">
          {filtered.map((conv) => (
            <div
              key={conv.id}
              className="rounded-lg bg-white dark:bg-[#121215] border border-zinc-200 dark:border-zinc-800 hover:border-teal-600 p-4 flex flex-wrap items-center justify-between gap-4 transition-colors"
            >
              <div className="space-y-1 max-w-2xl">
                <div className="flex flex-wrap items-center gap-2">
                  <MessageSquare className="w-3.5 h-3.5 text-teal-600" />
                  <h3 className="font-semibold text-sm text-zinc-900 dark:text-zinc-100">
                    {conv.title}
                  </h3>
                  <span className="px-1.5 py-0.2 rounded font-mono text-[10px] uppercase bg-zinc-100 dark:bg-zinc-800 text-zinc-600 dark:text-zinc-300">
                    {conv.language}
                  </span>
                  <span className="font-mono text-[11px] text-zinc-400">
                    {conv.message_count} msgs
                  </span>
                </div>
                <p className="text-xs text-zinc-500 line-clamp-1">{conv.last_message_preview}</p>
              </div>

              <div className="flex items-center gap-2">
                <Link
                  to={`/chat/${conv.id}`}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md bg-teal-600 hover:bg-teal-700 text-white text-xs font-semibold transition-colors"
                >
                  <span>{t('Resume', 'Reprendre', 'متابعة')}</span>
                  <ArrowRight className="w-3.5 h-3.5 rtl:rotate-180" />
                </Link>
                <button
                  type="button"
                  onClick={() => handleDelete(conv.id)}
                  className="p-1.5 rounded text-zinc-400 hover:text-red-600"
                  title="Delete"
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
