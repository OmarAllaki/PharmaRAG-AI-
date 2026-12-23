import React, { useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import {
  Activity,
  Bot,
  FileSearch,
  FileUp,
  GitCompare,
  History,
  Home,
  Languages,
  LayoutDashboard,
  LogIn,
  LogOut,
  Menu,
  Moon,
  Pill,
  ShieldCheck,
  Sun,
  X,
} from 'lucide-react';
import { useApp } from '../context/AppContext';
import type { Language } from '../types';
import { DisclaimerBanner } from './DisclaimerBanner';

export const Layout: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { user, darkMode, toggleDarkMode, language, setLanguage, compareIds, logout, t } = useApp();
  const location = useLocation();
  const navigate = useNavigate();
  const [sidebarOpen, setSidebarOpen] = useState(false);

  const navItems = [
    { path: '/', icon: Home, label: t('Overview', 'Accueil', 'الرئيسية') },
    { path: '/assistant', icon: Bot, label: t('AI Assistant', 'Assistant IA', 'المساعد الذكي') },
    { path: '/medications', icon: Pill, label: t('Medication Search', 'Médicaments', 'البحث عن الأدوية') },
    {
      path: '/compare',
      icon: GitCompare,
      label: t('Comparison', 'Comparateur', 'مقارنة الأدوية'),
      badge: compareIds.length > 0 ? String(compareIds.length) : undefined,
    },
    { path: '/upload', icon: FileUp, label: t('Document Upload', 'Importer Notice', 'رفع الوثائق') },
    {
      path: '/summarize',
      icon: FileSearch,
      label: t('Summarization', 'Synthèse Doc', 'تلخيص النشرات'),
    },
    { path: '/history', icon: History, label: t('Conversations', 'Historique', 'سجل المحادثات') },
  ];

  if (user?.role === 'admin') {
    navItems.push({
      path: '/admin',
      icon: LayoutDashboard,
      label: t('Admin Dashboard', 'Administration', 'لوحة الإدارة'),
    });
  }

  return (
    <div className="min-h-screen flex bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-slate-100">
      {/* Mobile Sidebar Backdrop */}
      {sidebarOpen && (
        <div
          onClick={() => setSidebarOpen(false)}
          className="fixed inset-0 bg-slate-900/50 z-30 lg:hidden backdrop-blur-xs"
        />
      )}

      {/* Sidebar */}
      <aside
        className={`fixed lg:static inset-y-0 start-0 z-40 w-68 bg-white dark:bg-slate-900 border-e border-slate-200 dark:border-slate-800 flex flex-col transition-transform duration-200 ${
          sidebarOpen ? 'translate-x-0' : '-translate-x-full rtl:translate-x-full lg:translate-x-0 lg:rtl:translate-x-0'
        }`}
      >
        <div className="h-16 px-5 flex items-center justify-between border-b border-slate-200 dark:border-slate-800">
          <Link to="/" className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-sky-600 to-teal-500 flex items-center justify-center text-white shadow-md shadow-sky-500/20">
              <Activity className="w-5 h-5" />
            </div>
            <div>
              <span className="font-extrabold text-base tracking-tight bg-gradient-to-r from-sky-600 to-teal-500 bg-clip-text text-transparent">
                PharmaRAG AI
              </span>
              <span className="block text-[10px] font-medium text-slate-500 dark:text-slate-400">
                Clinical RAG Intelligence
              </span>
            </div>
          </Link>
          <button
            type="button"
            onClick={() => setSidebarOpen(false)}
            className="lg:hidden p-1.5 rounded-lg text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <nav className="flex-1 p-3 space-y-1 overflow-y-auto">
          {navItems.map((item) => {
            const Icon = item.icon;
            const active =
              item.path === '/'
                ? location.pathname === '/'
                : location.pathname.startsWith(item.path);
            return (
              <Link
                key={item.path}
                to={item.path}
                onClick={() => setSidebarOpen(false)}
                className={`flex items-center justify-between px-3.5 py-2.5 rounded-xl text-sm font-medium transition-all ${
                  active
                    ? 'bg-gradient-to-r from-sky-600 to-teal-500 text-white shadow-sm shadow-sky-500/25'
                    : 'text-slate-600 dark:text-slate-300 hover:bg-sky-50 dark:hover:bg-slate-800/80 hover:text-sky-700 dark:hover:text-teal-300'
                }`}
              >
                <span className="flex items-center gap-3">
                  <Icon className="w-4 h-4 shrink-0" />
                  {item.label}
                </span>
                {item.badge && (
                  <span
                    className={`px-2 py-0.5 text-xs rounded-full font-bold ${
                      active
                        ? 'bg-white/25 text-white'
                        : 'bg-teal-100 text-teal-800 dark:bg-teal-900 dark:text-teal-200'
                    }`}
                  >
                    {item.badge}
                  </span>
                )}
              </Link>
            );
          })}
        </nav>

        <div className="p-3 border-t border-slate-200 dark:border-slate-800 space-y-2">
          <div className="rounded-xl bg-sky-50/90 dark:bg-slate-800/80 p-3 text-xs">
            <div className="flex items-center gap-1.5 font-semibold text-sky-800 dark:text-teal-300 mb-1">
              <ShieldCheck className="w-4 h-4" />
              {t('Zero-Hallucination Policy', 'Zéro Hallucination', 'سياسة عدم الاختلاق')}
            </div>
            <p className="text-[11px] text-slate-600 dark:text-slate-400">
              {t(
                'Hybrid BM25 + pgvector + Dosage Verifier active.',
                'Recherche hybride + vérificateur de doses actif.',
                'البحث الهجين والتحقق الصارم من الجرعات مفعل.'
              )}
            </p>
          </div>

          {user ? (
            <div className="flex items-center justify-between px-2 py-1.5">
              <div className="truncate">
                <p className="text-xs font-semibold truncate">{user.full_name}</p>
                <p className="text-[11px] text-slate-500 dark:text-slate-400 uppercase">
                  {user.role}
                </p>
              </div>
              <button
                type="button"
                onClick={() => {
                  logout();
                  navigate('/auth');
                }}
                title="Logout"
                className="p-2 rounded-lg text-slate-500 hover:text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-950/40 transition"
              >
                <LogOut className="w-4 h-4" />
              </button>
            </div>
          ) : (
            <Link
              to="/auth"
              className="w-full flex items-center justify-center gap-2 px-3 py-2 rounded-xl bg-sky-600 hover:bg-sky-700 text-white text-xs font-semibold transition"
            >
              <LogIn className="w-4 h-4" />
              {t('Sign In / Register', 'Connexion / Inscription', 'تسجيل الدخول')}
            </Link>
          )}
        </div>
      </aside>

      {/* Main Content Shell */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Top Bar */}
        <header className="h-16 bg-white/90 dark:bg-slate-900/90 backdrop-blur-md border-b border-slate-200 dark:border-slate-800 px-4 lg:px-8 flex items-center justify-between sticky top-0 z-20">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setSidebarOpen(true)}
              className="lg:hidden p-2 rounded-lg text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800"
            >
              <Menu className="w-5 h-5" />
            </button>
            <div className="hidden sm:flex items-center gap-2 text-xs text-slate-500 dark:text-slate-400">
              <span className="h-2 w-2 rounded-full bg-emerald-500 animate-pulse" />
              <span>
                {t(
                  'Sources: ANSM • EMA • FDA • WHO • Morocco MoH (DMP)',
                  'Sources : ANSM • EMA • FDA • OMS • Ministère Santé Maroc (DMP)',
                  'المصادر المعتمدة: ANSM • EMA • FDA • WHO • وزارة الصحة المغربية'
                )}
              </span>
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            {/* Language Switcher */}
            <div className="flex items-center gap-1 bg-slate-100 dark:bg-slate-800 p-1 rounded-xl border border-slate-200 dark:border-slate-700">
              <Languages className="w-3.5 h-3.5 text-slate-500 ms-1.5" />
              {(['en', 'fr', 'ar'] as Language[]).map((lang) => (
                <button
                  key={lang}
                  type="button"
                  onClick={() => setLanguage(lang)}
                  className={`px-2 py-1 rounded-lg text-xs font-semibold uppercase transition ${
                    language === lang
                      ? 'bg-white dark:bg-slate-950 text-sky-600 dark:text-teal-400 shadow-xs'
                      : 'text-slate-500 hover:text-slate-800 dark:hover:text-slate-200'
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
              aria-label="Toggle Dark Mode"
              className="p-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-600 dark:text-slate-300 hover:border-sky-400 transition"
            >
              {darkMode ? <Sun className="w-4 h-4 text-amber-400" /> : <Moon className="w-4 h-4" />}
            </button>
          </div>
        </header>

        {/* Page Body */}
        <main className="flex-1 p-4 lg:p-8 max-w-7xl w-full mx-auto space-y-5">
          <DisclaimerBanner />
          {children}
        </main>
      </div>
    </div>
  );
};
