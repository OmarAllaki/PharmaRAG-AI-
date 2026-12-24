import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { useApp } from '../context/AppContext';
import { apiClient } from '../services/api';
import type { ConversationSummary } from '../types';

export const ConversationHistoryPage: React.FC = () => {
  const { user, activateDemoSession } = useApp();
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let mounted = true;
    const load = async () => {
      try {
        if (!user) await activateDemoSession('admin');
        const list = await apiClient.listConversations();
        if (mounted) setConversations(list);
      } catch {
        // ignore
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
    } catch {
      // ignore
    }
  };

  return (
    <div className="max-w-3xl mx-auto px-5 py-8 space-y-6">
      <div className="flex items-baseline justify-between gap-3">
        <h1 className="text-2xl font-semibold text-neutral-900 tracking-tight">
          Questions précédentes
        </h1>
        <Link
          to="/chat"
          className="text-xs font-medium text-neutral-700 underline underline-offset-4 hover:text-neutral-900"
        >
          ← Poser une nouvelle question
        </Link>
      </div>

      {loading ? (
        <p className="text-sm text-neutral-500">Chargement...</p>
      ) : conversations.length === 0 ? (
        <div className="bg-white border border-neutral-200 rounded-md p-8 text-center text-sm text-neutral-500">
          Aucune question enregistrée pour le moment.
        </div>
      ) : (
        <div className="bg-white border border-neutral-200 rounded-md divide-y divide-neutral-200">
          {conversations.map((conv) => (
            <div
              key={conv.id}
              className="p-4 flex flex-wrap items-center justify-between gap-4"
            >
              <div className="min-w-0 flex-1 space-y-0.5">
                <Link
                  to={`/chat/${conv.id}`}
                  className="font-medium text-sm text-neutral-900 hover:underline block truncate"
                >
                  {conv.title}
                </Link>
                <p className="text-xs text-neutral-500 truncate">{conv.last_message_preview}</p>
              </div>

              <div className="flex items-center gap-3 text-xs">
                <Link
                  to={`/chat/${conv.id}`}
                  className="font-medium text-neutral-800 underline underline-offset-4"
                >
                  Ouvrir
                </Link>
                <button
                  type="button"
                  onClick={() => handleDelete(conv.id)}
                  className="text-neutral-400 hover:text-red-700"
                >
                  Supprimer
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
