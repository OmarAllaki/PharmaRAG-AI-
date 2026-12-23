import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { KeyRound, Loader2, ShieldCheck, UserCheck, UserPlus } from 'lucide-react';
import { apiClient } from '../api/client';
import { useApp } from '../context/AppContext';
import type { Language } from '../types';

export const AuthPage: React.FC = () => {
  const { setSession, language, t } = useApp();
  const navigate = useNavigate();

  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [fullName, setFullName] = useState('');
  const [prefLang, setPrefLang] = useState<Language>(language);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const res =
        mode === 'login'
          ? await apiClient.login({ email, password })
          : await apiClient.register({
              email,
              password,
              full_name: fullName,
              preferred_language: prefLang,
            });
      setSession(res.access_token, res.user);
      navigate('/assistant');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Authentication failed');
    } finally {
      setLoading(false);
    }
  };

  const quickDemoLogin = async (demoEmail: string, demoPassword: string) => {
    setEmail(demoEmail);
    setPassword(demoPassword);
    setError(null);
    setLoading(true);
    try {
      const res = await apiClient.login({ email: demoEmail, password: demoPassword });
      setSession(res.access_token, res.user);
      navigate('/assistant');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Demo login failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-md mx-auto py-6 animate-fade-in">
      <div className="rounded-3xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 p-7 shadow-sm">
        <div className="flex items-center gap-3 mb-6">
          <div className="w-11 h-11 rounded-2xl bg-gradient-to-br from-sky-600 to-teal-500 text-white flex items-center justify-center shadow-sm">
            <KeyRound className="w-5 h-5" />
          </div>
          <div>
            <h1 className="text-xl font-extrabold text-slate-900 dark:text-white">
              {mode === 'login'
                ? t('Sign in to PharmaRAG AI', 'Connexion à PharmaRAG AI', 'تسجيل الدخول إلى PharmaRAG AI')
                : t('Create Clinical Account', 'Créer un Compte', 'إنشاء حساب جديد')}
            </h1>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              {t(
                'JWT-secured access to RAG chat, document upload & history',
                'Accès sécurisé JWT à l’assistant RAG et aux documents',
                'وصول آمن للمساعد الدوائي وسجل المحادثات'
              )}
            </p>
          </div>
        </div>

        {/* Mode Switch Tabs */}
        <div className="grid grid-cols-2 gap-1 p-1 rounded-xl bg-slate-100 dark:bg-slate-800 mb-5">
          <button
            type="button"
            onClick={() => {
              setMode('login');
              setError(null);
            }}
            className={`py-2 rounded-lg text-xs font-bold transition ${
              mode === 'login'
                ? 'bg-white dark:bg-slate-950 text-sky-600 dark:text-teal-400 shadow-xs'
                : 'text-slate-500'
            }`}
          >
            {t('Sign In', 'Connexion', 'تسجيل الدخول')}
          </button>
          <button
            type="button"
            onClick={() => {
              setMode('register');
              setError(null);
            }}
            className={`py-2 rounded-lg text-xs font-bold transition ${
              mode === 'register'
                ? 'bg-white dark:bg-slate-950 text-sky-600 dark:text-teal-400 shadow-xs'
                : 'text-slate-500'
            }`}
          >
            {t('Register', 'Inscription', 'إنشاء حساب')}
          </button>
        </div>

        {error && (
          <div className="mb-4 rounded-xl bg-rose-50 dark:bg-rose-950/50 border border-rose-200 dark:border-rose-800 px-3.5 py-2.5 text-xs text-rose-700 dark:text-rose-300">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          {mode === 'register' && (
            <div>
              <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                {t('Full Name', 'Nom Complet', 'الاسم الكامل')}
              </label>
              <input
                type="text"
                required
                minLength={2}
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="Dr. Amina El Idrissi"
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 text-sm focus:outline-none focus:ring-2 focus:ring-sky-500"
              />
            </div>
          )}

          <div>
            <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
              {t('Email Address', 'Adresse Email', 'البريد الإلكتروني')}
            </label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="pharmacist@pharmarag.ai"
              className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 text-sm focus:outline-none focus:ring-2 focus:ring-sky-500"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
              {t('Password', 'Mot de Passe', 'كلمة المرور')}
            </label>
            <input
              type="password"
              required
              minLength={8}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••••••"
              className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 text-sm focus:outline-none focus:ring-2 focus:ring-sky-500"
            />
          </div>

          {mode === 'register' && (
            <div>
              <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                {t('Preferred Language', 'Langue Préférée', 'اللغة المفضلة')}
              </label>
              <select
                value={prefLang}
                onChange={(e) => setPrefLang(e.target.value as Language)}
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 text-sm"
              >
                <option value="en">English</option>
                <option value="fr">Français</option>
                <option value="ar">العربية</option>
              </select>
            </div>
          )}

          <button
            type="submit"
            disabled={loading}
            className="w-full py-2.5 px-4 rounded-xl bg-gradient-to-r from-sky-600 to-teal-500 hover:from-sky-700 hover:to-teal-600 text-white font-semibold text-sm flex items-center justify-center gap-2 shadow-sm disabled:opacity-60 transition"
          >
            {loading ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : mode === 'login' ? (
              <UserCheck className="w-4 h-4" />
            ) : (
              <UserPlus className="w-4 h-4" />
            )}
            {mode === 'login'
              ? t('Sign In', 'Se Connecter', 'دخول')
              : t('Create Account', 'Créer le Compte', 'تسجيل')}
          </button>
        </form>

        {/* Instant Demo Access Cards */}
        <div className="mt-6 pt-5 border-t border-slate-200 dark:border-slate-800 space-y-2.5">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
            {t('Quick Evaluation Accounts', 'Comptes de Démonstration Rapide', 'حسابات تجريبية فورية')}
          </p>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
            <button
              type="button"
              disabled={loading}
              onClick={() => quickDemoLogin('admin@pharmarag.ai', 'PharmaAdmin2026!')}
              className="flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl border border-sky-200 dark:border-sky-800 bg-sky-50/70 dark:bg-sky-950/40 hover:bg-sky-100 dark:hover:bg-sky-900/50 text-sky-700 dark:text-sky-300 text-xs font-semibold transition"
            >
              <ShieldCheck className="w-3.5 h-3.5" />
              Admin Lead
            </button>
            <button
              type="button"
              disabled={loading}
              onClick={() => quickDemoLogin('pharmacist@pharmarag.ai', 'PharmaDemo2026!')}
              className="flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl border border-teal-200 dark:border-teal-800 bg-teal-50/70 dark:bg-teal-950/40 hover:bg-teal-100 dark:hover:bg-teal-900/50 text-teal-700 dark:text-teal-300 text-xs font-semibold transition"
            >
              <UserCheck className="w-3.5 h-3.5" />
              Pharmacist Demo
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
