import React, { useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import {
  Activity,
  Compass,
  FileUp,
  GitCompare,
  History,
  KeyRound,
  LayoutDashboard,
  Menu,
  MessageSquare,
  Moon,
  Pill,
  Search,
  Settings,
  Sun,
  X,
} from 'lucide-react';
import { DisclaimerBanner } from '../components/DisclaimerBanner';
import { useApp } from '../context/AppContext';
import type { Language } from '../types';

export const SidebarLayout: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { user, darkMode, toggleDarkMode, language, setLanguage, compareIds, t } = useApp();
  const location = useLocation();
  const navigate = useNavigate();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [quickSearch, setQuickSearch] = useState('');

  const navGroups = [
    {
      label: t('WORKSPACE', 'ESPACE DE TRAVAIL', 'مساحة العمل'),
      items: [
        {
          path: '/',
          icon: Compass,
          label: t('Overview & Architecture', 'Accueil & Architecture', 'الرئيسية والمعمارية'),
          match: (p: string) => p === '/' || p === '/landing',
        },
        {
          path: '/dashboard',
          icon: LayoutDashboard,
          label: t('Dashboard', 'Tableau de Bord', 'لوحة التحكم'),
          match: (p: string) => p.startsWith('/dashboard'),
        },
        {
          path: '/chat',
          icon: MessageSquare,
          label: t('AI Pharmaceutical Chat', 'Chat Pharmaceutique IA', 'المحادثة الدوائية الذكية'),
          match: (p: string) => p.startsWith('/chat') || p.startsWith('/assistant'),
        },
      ],
    },
    {
      label: t('KNOWLEDGE BASES', 'BASES DE CONNAISSANCES', 'قواعد المعرفة'),
      items: [
        {
          path: '/medicines',
          icon: Pill,
          label: t('Medicine Search (OpenFDA)', 'Recherche Médicaments', 'البحث عن الأدوية'),
          match: (p: string) =>
            p.startsWith('/medicines') || p.startsWith('/drugs') || p.startsWith('/medications'),
        },
        {
          path: '/documents',
          icon: FileUp,
          label: t('PDF Document Analysis', 'Analyse Notices PDF', 'تحليل ملفات PDF'),
          match: (p: string) =>
            p.startsWith('/documents') ||
            p.startsWith('/pdf-analysis') ||
            p.startsWith('/upload') ||
            p.startsWith('/summarize'),
        },
        {
          path: '/compare',
          icon: GitCompare,
          label: t('Compare Medicines', 'Comparateur', 'مقارنة الأدوية'),
          badge: compareIds.length > 0 ? String(compareIds.length) : undefined,
          match: (p: string) => p.startsWith('/compare'),
        },
      ],
    },
    {
      label: t('SYSTEM & RECORDS', 'SYSTÈME & HISTORIQUE', 'النظام والسجلات'),
      items: [
        {
          path: '/history',
          icon: History,
          label: t('Chat History', 'Historique Chat', 'سجل المحادثات'),
          match: (p: string) => p.startsWith('/history'),
        },
        {
          path: '/settings',
          icon: Settings,
          label: t('Settings & Evaluation', 'Paramètres & Évaluation', 'الإعدادات والتقييم'),
          match: (p: string) =>
            p.startsWith('/settings') || p.startsWith('/evaluation') || p.startsWith('/admin'),
        },
        {
          path: '/auth',
          icon: KeyRound,
          label: t('Authentication', 'Authentification', 'تسجيل الدخول'),
          match: (p: string) => p.startsWith('/auth'),
        },
      ],
    },
  ];

  const handleQuickJump = (e: React.FormEvent) => {
    e.preventDefault();
    if (!quickSearch.trim()) return;
    navigate(`/medicines?q=${encodeURIComponent(quickSearch.trim())}`);
    setQuickSearch('');
  };

  return (
    <div className="min-h-screen flex bg-[#FAFAFA] dark:bg-[#09090B] text-zinc-900 dark:text-zinc-100">
      {sidebarOpen && (
        <div
          onClick={() => setSidebarOpen(false)}
          className="fixed inset-0 bg-black/50 z-30 lg:hidden"
        />
      )}

      {/* Linear / Vercel Precision Sidebar */}
      <aside
        className={`fixed lg:static inset-y-0 start-0 z-40 w-64 bg-white dark:bg-[#121215] border-e border-zinc-200 dark:border-zinc-800 flex flex-col shrink-0 transition-transform duration-150 ${
          sidebarOpen
            ? 'translate-x-0'
            : '-translate-x-full rtl:translate-x-full lg:translate-x-0 lg:rtl:translate-x-0'
        }`}
      >
        {/* MediRAG Identity */}
        <div className="h-14 px-4 flex items-center justify-between border-b border-zinc-200 dark:border-zinc-800">
          <Link to="/" className="flex items-center gap-2.5">
            <div className="w-7 h-7 rounded-md bg-teal-600 text-white flex items-center justify-center shrink-0">
              <Activity className="w-4 h-4" />
            </div>
            <div className="leading-none">
              <span className="font-bold text-sm tracking-tight text-zinc-900 dark:text-zinc-100">
                MediRAG
              </span>
              <span className="block font-mono text-[10px] text-zinc-500 dark:text-zinc-400 mt-0.5">
                Pharmaceutical RAG
              </span>
            </div>
          </Link>
          <button
            type="button"
            onClick={() => setSidebarOpen(false)}
            className="lg:hidden p-1 rounded text-zinc-500 hover:bg-zinc-100 dark:hover:bg-zinc-800"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Navigation Links */}
        <nav className="flex-1 px-2.5 py-4 space-y-5 overflow-y-auto">
          {navGroups.map((group, gIdx) => (
            <div key={gIdx} className="space-y-0.5">
              <p className="px-2.5 pb-1 font-mono text-[10px] font-semibold uppercase tracking-wider text-zinc-400 dark:text-zinc-500">
                {group.label}
              </p>
              {group.items.map((item) => {
                const Icon = item.icon;
                const active = item.match(location.pathname);
                return (
                  <Link
                    key={item.path}
                    to={item.path}
                    onClick={() => setSidebarOpen(false)}
                    className={`flex items-center justify-between px-2.5 py-1.5 rounded-md text-xs font-medium transition-colors ${
                      active
                        ? 'bg-zinc-100 text-zinc-950 font-semibold dark:bg-zinc-800/90 dark:text-white'
                        : 'text-zinc-600 dark:text-zinc-400 hover:bg-zinc-50 dark:hover:bg-zinc-800/50 hover:text-zinc-900 dark:hover:text-zinc-200'
                    }`}
                  >
                    <span className="flex items-center gap-2.5 truncate">
                      <Icon
                        className={`w-3.5 h-3.5 shrink-0 ${
                          active ? 'text-teal-600 dark:text-teal-400' : 'text-zinc-400'
                        }`}
                      />
                      <span className="truncate">{item.label}</span>
                    </span>
                    {item.badge && (
                      <span className="px-1.5 py-0.2 rounded font-mono text-[10px] font-semibold bg-teal-600 text-white">
                        {item.badge}
                      </span>
                    )}
                  </Link>
                );
              })}
            </div>
          ))}
        </nav>

        {/* Runtime Stack Footer */}
        <div className="p-3 border-t border-zinc-200 dark:border-zinc-800">
          <div className="rounded-md bg-[#FAFAFA] dark:bg-[#09090B] border border-zinc-200 dark:border-zinc-800 p-2.5 text-[11px]">
            <div className="flex items-center gap-1.5 font-medium text-zinc-800 dark:text-zinc-200">
              <span className="w-1.5 h-1.5 rounded-full bg-teal-500" />
              <span>OpenFDA · Ollama Llama 3</span>
            </div>
            <p className="font-mono text-[10px] text-zinc-400 mt-0.5">
              pgvector · BGE-M3 · Reranker
            </p>
          </div>
        </div>
      </aside>

      {/* Main Workspace */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Top Command Bar */}
        <header className="h-14 bg-white/95 dark:bg-[#121215]/95 backdrop-blur border-b border-zinc-200 dark:border-zinc-800 px-4 lg:px-8 flex items-center justify-between gap-3 sticky top-0 z-20">
          <div className="flex items-center gap-3 flex-1 max-w-md">
            <button
              type="button"
              onClick={() => setSidebarOpen(true)}
              aria-label="Open navigation"
              className="lg:hidden p-1.5 rounded-md border border-zinc-200 dark:border-zinc-800 text-zinc-600 dark:text-zinc-300"
            >
              <Menu className="w-4 h-4" />
            </button>

            <form onSubmit={handleQuickJump} className="relative flex-1 hidden sm:block">
              <Search className="w-3.5 h-3.5 text-zinc-400 absolute start-3 top-1/2 -translate-y-1/2 pointer-events-none" />
              <input
                type="text"
                value={quickSearch}
                onChange={(e) => setQuickSearch(e.target.value)}
                placeholder={t(
                  'Quick medicine search (e.g., Ibuprofen, Amoxicillin)...',
                  'Recherche rapide médicament (ex: Ibuprofen, Amoxicillin)...',
                  'بحث سريع عن دواء...'
                )}
                className="w-full ps-8 pe-3 py-1.5 rounded-md border border-zinc-200 dark:border-zinc-800 bg-[#FAFAFA] dark:bg-[#09090B] text-xs placeholder:text-zinc-400 focus:outline-none focus:border-teal-600"
              />
            </form>
          </div>

          <div className="flex items-center gap-2">
            {user && (
              <Link
                to="/auth"
                className="hidden md:inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md border border-zinc-200 dark:border-zinc-800 bg-[#FAFAFA] dark:bg-[#09090B] text-xs text-zinc-700 dark:text-zinc-300 hover:border-teal-500 transition-colors"
              >
                <span className="w-1.5 h-1.5 rounded-full bg-teal-600" />
                <span className="truncate max-w-[110px]">{user.full_name}</span>
                <span className="font-mono text-[10px] uppercase text-zinc-400">
                  {user.role}
                </span>
              </Link>
            )}

            {/* Trilingual FR | EN | AR Switcher */}
            <div
              role="group"
              aria-label="Language Switcher"
              className="inline-flex items-center rounded-md border border-zinc-200 dark:border-zinc-800 bg-[#FAFAFA] dark:bg-[#09090B] p-0.5"
            >
              {(['fr', 'en', 'ar'] as Language[]).map((lang) => (
                <button
                  key={lang}
                  type="button"
                  onClick={() => setLanguage(lang)}
                  className={`px-2 py-0.5 rounded font-mono text-[11px] font-semibold uppercase transition-colors ${
                    language === lang
                      ? 'bg-zinc-900 text-white dark:bg-teal-600'
                      : 'text-zinc-500 hover:text-zinc-900 dark:hover:text-zinc-200'
                  }`}
                >
                  {lang}
                </button>
              ))}
            </div>

            {/* Dark Mode Toggle */}
            <button
              type="button"
              onClick={toggleDarkMode}
              aria-label="Toggle theme"
              className="p-1.5 rounded-md border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-[#09090B] text-zinc-600 dark:text-zinc-300 hover:border-teal-500 transition-colors"
            >
              {darkMode ? <Sun className="w-4 h-4 text-amber-400" /> : <Moon className="w-4 h-4" />}
            </button>
          </div>
        </header>

        {/* Page Body */}
        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-7xl w-full mx-auto space-y-5">
          <DisclaimerBanner />
          {children}
        </main>
      </div>
    </div>
  );
};
