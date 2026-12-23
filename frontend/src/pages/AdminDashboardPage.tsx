import React, { useEffect, useState } from 'react';
import {
  Activity,
  AlertCircle,
  CheckCircle2,
  Database,
  FileText,
  Gauge,
  LayoutDashboard,
  Loader2,
  RefreshCw,
  Trash2,
  Users,
} from 'lucide-react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { apiClient } from '../api/client';
import { useApp } from '../context/AppContext';
import type { AdminDashboardStats, DocumentBrief, User } from '../types';

export const AdminDashboardPage: React.FC = () => {
  const { user, t } = useApp();

  const [stats, setStats] = useState<AdminDashboardStats | null>(null);
  const [queries, setQueries] = useState<Record<string, unknown>[]>([]);
  const [errors, setErrors] = useState<Record<string, unknown>[]>([]);
  const [users, setUsers] = useState<User[]>([]);
  const [docs, setDocs] = useState<DocumentBrief[]>([]);
  const [activeTab, setActiveTab] = useState<'queries' | 'documents' | 'errors' | 'users'>('queries');
  const [loading, setLoading] = useState(true);
  const [errMsg, setErrMsg] = useState<string | null>(null);

  const loadAll = async () => {
    setLoading(true);
    setErrMsg(null);
    try {
      const [s, q, e, u, d] = await Promise.all([
        apiClient.getAdminStats(),
        apiClient.getAdminQueries(),
        apiClient.getAdminErrors(),
        apiClient.getAdminUsers(),
        apiClient.listDocuments(),
      ]);
      setStats(s);
      setQueries(q);
      setErrors(e);
      setUsers(u);
      setDocs(d);
    } catch (err) {
      setErrMsg(err instanceof Error ? err.message : 'Failed to load admin telemetry');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (user?.role === 'admin') {
      loadAll();
    } else {
      setLoading(false);
    }
  }, [user]);

  if (!user || user.role !== 'admin') {
    return (
      <div className="rounded-3xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 p-12 text-center space-y-2">
        <p className="font-bold text-rose-600">Administrator Access Required</p>
        <p className="text-xs text-slate-500">
          Sign in with an administrator account (e.g. admin@pharmarag.ai) to view RAG telemetry and system management.
        </p>
      </div>
    );
  }

  const handleResolveError = async (id: string) => {
    await apiClient.resolveAdminError(id);
    loadAll();
  };

  const handleToggleUserActive = async (target: User) => {
    await apiClient.updateAdminUser(target.id, { is_active: !target.is_active });
    loadAll();
  };

  const handleChangeRole = async (target: User, role: User['role']) => {
    await apiClient.updateAdminUser(target.id, { role });
    loadAll();
  };

  const handleDeleteDoc = async (id: string) => {
    await apiClient.deleteDocument(id);
    loadAll();
  };

  return (
    <div className="space-y-6 animate-fade-in">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-extrabold text-slate-900 dark:text-white flex items-center gap-2.5">
            <LayoutDashboard className="w-6 h-6 text-sky-600 dark:text-teal-400" />
            {t(
              'Admin RAG Telemetry & Governance Dashboard',
              'Tableau de Bord d’Administration RAG',
              'لوحة الإدارة ومراقبة أداء RAG'
            )}
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Monitor hybrid retrieval quality, vector chunks, user roles, and document ingestion errors.
          </p>
        </div>

        <button
          type="button"
          onClick={loadAll}
          className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs font-semibold hover:border-sky-400 transition"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
          Refresh Telemetry
        </button>
      </div>

      {errMsg && (
        <div className="rounded-xl bg-rose-50 border border-rose-200 p-3 text-xs text-rose-700">
          {errMsg}
        </div>
      )}

      {loading && !stats ? (
        <div className="py-20 flex items-center justify-center gap-2 text-sm text-slate-500">
          <Loader2 className="w-5 h-5 animate-spin text-sky-600" /> Loading telemetry...
        </div>
      ) : (
        stats && (
          <>
            {/* KPI Metric Cards */}
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
              {[
                {
                  label: 'Indexed Documents & Chunks',
                  val: `${stats.total_documents} docs / ${stats.total_chunks} chunks`,
                  icon: Database,
                  color: 'text-sky-600',
                },
                {
                  label: 'RAG Queries & Avg Latency',
                  val: `${stats.total_queries} (${stats.avg_latency_ms} ms)`,
                  icon: Gauge,
                  color: 'text-teal-600',
                },
                {
                  label: 'Avg Retrieval Confidence',
                  val: `${Math.round(stats.avg_confidence_score * 100)}% (Cache: ${stats.cache_hit_rate}%)`,
                  icon: Activity,
                  color: 'text-emerald-600',
                },
                {
                  label: 'Users / Unresolved Errors',
                  val: `${stats.total_users} users / ${stats.unresolved_errors} errors`,
                  icon: AlertCircle,
                  color: stats.unresolved_errors > 0 ? 'text-amber-600' : 'text-slate-600',
                },
              ].map((kpi, idx) => {
                const Icon = kpi.icon;
                return (
                  <div
                    key={idx}
                    className="rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 p-4 shadow-xs"
                  >
                    <div className="flex items-center justify-between mb-1.5">
                      <span className="text-xs text-slate-500">{kpi.label}</span>
                      <Icon className={`w-4 h-4 ${kpi.color}`} />
                    </div>
                    <p className="text-base font-extrabold text-slate-900 dark:text-white">
                      {kpi.val}
                    </p>
                  </div>
                );
              })}
            </div>

            {/* Recharts Analytics Grid */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
              <div className="rounded-3xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 p-5 shadow-xs">
                <h2 className="text-sm font-bold mb-4">
                  RAG Retrieval Confidence (%) & Query Latency Trend
                </h2>
                <div className="h-56">
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart
                      data={
                        stats.recent_latency_trend.length > 0
                          ? stats.recent_latency_trend
                          : [{ query_num: 'Init', confidence: 85, latency_ms: 18 }]
                      }
                    >
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="query_num" tick={{ fontSize: 11 }} />
                      <YAxis tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Area
                        type="monotone"
                        dataKey="confidence"
                        stroke="#0284c7"
                        fill="#0ea5e9"
                        fillOpacity={0.2}
                        name="Confidence %"
                      />
                      <Area
                        type="monotone"
                        dataKey="latency_ms"
                        stroke="#0d9488"
                        fill="#14b8a6"
                        fillOpacity={0.15}
                        name="Latency (ms)"
                      />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
              </div>

              <div className="rounded-3xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 p-5 shadow-xs">
                <h2 className="text-sm font-bold mb-4">
                  Indexed Documents by Regulatory Authority
                </h2>
                <div className="h-56">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={stats.documents_by_authority}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="authority" tick={{ fontSize: 11 }} />
                      <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Bar dataKey="count" fill="#0d9488" radius={[8, 8, 0, 0]} name="Documents" />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
            </div>

            {/* Management Tabs */}
            <div className="rounded-3xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 p-6 shadow-sm space-y-4">
              <div className="flex flex-wrap gap-2 border-b border-slate-200 dark:border-slate-800 pb-3">
                {[
                  { id: 'queries', label: `RAG Queries (${queries.length})`, icon: Activity },
                  { id: 'documents', label: `Documents (${docs.length})`, icon: FileText },
                  { id: 'errors', label: `Processing Errors (${errors.length})`, icon: AlertCircle },
                  { id: 'users', label: `Users (${users.length})`, icon: Users },
                ].map((tab) => {
                  const Icon = tab.icon;
                  return (
                    <button
                      key={tab.id}
                      type="button"
                      onClick={() => setActiveTab(tab.id as typeof activeTab)}
                      className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-bold transition ${
                        activeTab === tab.id
                          ? 'bg-sky-600 text-white'
                          : 'bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300'
                      }`}
                    >
                      <Icon className="w-3.5 h-3.5" />
                      {tab.label}
                    </button>
                  );
                })}
              </div>

              {activeTab === 'queries' && (
                <div className="overflow-x-auto">
                  <table className="w-full text-xs text-start">
                    <thead>
                      <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-500">
                        <th className="py-2 px-3 text-start">Query</th>
                        <th className="py-2 px-3 text-start">Mode</th>
                        <th className="py-2 px-3 text-start">Confidence</th>
                        <th className="py-2 px-3 text-start">Scores (Vec / BM25 / Rerank)</th>
                        <th className="py-2 px-3 text-start">Latency</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                      {queries.map((q) => (
                        <tr key={String(q.id)}>
                          <td className="py-2.5 px-3 font-medium max-w-md truncate">
                            {String(q.original_query)}
                          </td>
                          <td className="py-2.5 px-3 uppercase">{String(q.retrieval_mode)}</td>
                          <td className="py-2.5 px-3 font-bold text-teal-600">
                            {Math.round(Number(q.confidence_score || 0) * 100)}%
                          </td>
                          <td className="py-2.5 px-3 text-slate-500">
                            {Number(q.top_semantic_score).toFixed(2)} /{' '}
                            {Number(q.top_bm25_score).toFixed(2)} /{' '}
                            {Number(q.top_rerank_score).toFixed(2)}
                          </td>
                          <td className="py-2.5 px-3">{Number(q.latency_ms).toFixed(1)} ms</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}

              {activeTab === 'documents' && (
                <div className="overflow-x-auto">
                  <table className="w-full text-xs text-start">
                    <thead>
                      <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-500">
                        <th className="py-2 px-3 text-start">Title</th>
                        <th className="py-2 px-3 text-start">Authority</th>
                        <th className="py-2 px-3 text-start">Chunks</th>
                        <th className="py-2 px-3 text-start">Status</th>
                        <th className="py-2 px-3 text-end">Action</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                      {docs.map((d) => (
                        <tr key={d.id}>
                          <td className="py-2.5 px-3 font-semibold">{d.title}</td>
                          <td className="py-2.5 px-3">{d.source_authority}</td>
                          <td className="py-2.5 px-3">{d.chunk_count}</td>
                          <td className="py-2.5 px-3 uppercase text-emerald-600 font-bold">
                            {d.status}
                          </td>
                          <td className="py-2.5 px-3 text-end">
                            <button
                              type="button"
                              onClick={() => handleDeleteDoc(d.id)}
                              className="p-1.5 rounded-lg text-rose-600 hover:bg-rose-50"
                            >
                              <Trash2 className="w-3.5 h-3.5" />
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}

              {activeTab === 'errors' && (
                <div className="overflow-x-auto">
                  {errors.length === 0 ? (
                    <p className="text-xs text-slate-500 py-6 text-center">
                      Zero document processing errors recorded.
                    </p>
                  ) : (
                    <table className="w-full text-xs text-start">
                      <thead>
                        <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-500">
                          <th className="py-2 px-3 text-start">Filename</th>
                          <th className="py-2 px-3 text-start">Stage</th>
                          <th className="py-2 px-3 text-start">Error Message</th>
                          <th className="py-2 px-3 text-end">Status</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                        {errors.map((err) => (
                          <tr key={String(err.id)}>
                            <td className="py-2.5 px-3 font-semibold">{String(err.filename)}</td>
                            <td className="py-2.5 px-3 uppercase">{String(err.stage)}</td>
                            <td className="py-2.5 px-3 text-rose-600">{String(err.error_message)}</td>
                            <td className="py-2.5 px-3 text-end">
                              {err.resolved ? (
                                <span className="inline-flex items-center gap-1 text-emerald-600 font-bold">
                                  <CheckCircle2 className="w-3.5 h-3.5" /> Resolved
                                </span>
                              ) : (
                                <button
                                  type="button"
                                  onClick={() => handleResolveError(String(err.id))}
                                  className="px-2.5 py-1 rounded-lg bg-amber-100 text-amber-800 font-semibold"
                                >
                                  Mark Resolved
                                </button>
                              )}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  )}
                </div>
              )}

              {activeTab === 'users' && (
                <div className="overflow-x-auto">
                  <table className="w-full text-xs text-start">
                    <thead>
                      <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-500">
                        <th className="py-2 px-3 text-start">Full Name</th>
                        <th className="py-2 px-3 text-start">Email</th>
                        <th className="py-2 px-3 text-start">Role</th>
                        <th className="py-2 px-3 text-end">Status</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                      {users.map((u) => (
                        <tr key={u.id}>
                          <td className="py-2.5 px-3 font-semibold">{u.full_name}</td>
                          <td className="py-2.5 px-3">{u.email}</td>
                          <td className="py-2.5 px-3">
                            <select
                              value={u.role}
                              onChange={(e) => handleChangeRole(u, e.target.value as User['role'])}
                              className="px-2 py-1 rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950"
                            >
                              <option value="user">user</option>
                              <option value="pharmacist">pharmacist</option>
                              <option value="admin">admin</option>
                            </select>
                          </td>
                          <td className="py-2.5 px-3 text-end">
                            <button
                              type="button"
                              disabled={u.id === user.id}
                              onClick={() => handleToggleUserActive(u)}
                              className={`px-2.5 py-1 rounded-lg font-semibold ${
                                u.is_active
                                  ? 'bg-emerald-100 text-emerald-800'
                                  : 'bg-rose-100 text-rose-800'
                              } disabled:opacity-50`}
                            >
                              {u.is_active ? 'Active' : 'Suspended'}
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </>
        )
      )}
    </div>
  );
};
