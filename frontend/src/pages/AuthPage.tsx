import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { KeyRound, Loader2, LogOut, ShieldCheck, UserCheck, UserPlus } from 'lucide-react';
import { useApp } from '../context/AppContext';
import { apiClient } from '../services/api';
import type { Language } from '../types';

export const AuthPage: React.FC = () => {
  const { user, setSession, activateDemoSession, logout, language, t } = useApp();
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
      navigate('/dashboard');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Authentication failed');
    } finally {
      setLoading(false);
    }
  };

  const handleQuickRole = async (role: 'admin' | 'pharmacist') => {
    setLoading(true);
    setError(null);
    try {
      await activateDemoSession(role);
      navigate(role === 'admin' ? '/dashboard' : '/chat');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Session switch failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-md mx-auto py-4 space-y-4">
      {user && (
        <div className="rounded-lg bg-white dark:bg-[#121215] border border-zinc-200 dark:border-zinc-800 p-4 flex items-center justify-between gap-3 text-xs">
          <div>
            <span className="font-mono text-[10px] uppercase text-teal-600 font-semibold block">
              {t('ACTIVE SESSION', 'SESSION ACTIVE', 'الجلسة النشطة')}
            </span>
            <p className="font-bold text-sm text-zinc-900 dark:text-zinc-100">{user.full_name}</p>
            <p className="font-mono text-zinc-500">
              {user.email} · {user.role.toUpperCase()}
            </p>
          </div>
          <button
            type="button"
            onClick={logout}
            className="inline-flex items-center gap-1 px-3 py-1.5 rounded-md border border-zinc-200 dark:border-zinc-800 hover:text-red-600 font-semibold"
          >
            <LogOut className="w-3.5 h-3.5" />
            <span>{t('Sign Out', 'Déconnexion', 'خروج')}</span>
          </button>
        </div>
      )}

      <div className="rounded-lg bg-white dark:bg-[#121215] border border-zinc-200 dark:border-zinc-800 p-6 space-y-5">
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 rounded-md bg-teal-600 text-white flex items-center justify-center shrink-0">
            <KeyRound className="w-4 h-4" />
          </div>
          <div>
            <h1 className="text-base font-bold text-zinc-900 dark:text-zinc-100">
              {t(
                'MediRAG Authentication',
                'Authentification MediRAG',
                'تسجيل الدخول إلى MediRAG'
              )}
            </h1>
            <p className="text-xs text-zinc-500">
              {t(
                'User & session isolation for uploaded PDFs and chat history',
                'Isolation par utilisateur/session des PDF importés et de l’historique',
                'عزل ملفات PDF وسجل المحادثات لكل مستخدم'
              )}
            </p>
          </div>
        </div>

        {/* 1-Click Demo Accounts */}
        <div className="space-y-2">
          <p className="font-mono text-[10px] uppercase tracking-wider font-semibold text-zinc-400">
            {t('1-CLICK DEMO SESSIONS', 'SESSIONS DÉMO EN 1 CLIC', 'جلسات تجريبية بنقرة واحدة')}
          </p>
          <div className="grid grid-cols-2 gap-2">
            <button
              type="button"
              disabled={loading}
              onClick={() => handleQuickRole('admin')}
              className="flex items-center justify-center gap-1.5 px-3 py-2 rounded-md bg-zinc-900 hover:bg-zinc-800 dark:bg-teal-600 dark:hover:bg-teal-500 text-white text-xs font-semibold transition-colors"
            >
              <ShieldCheck className="w-3.5 h-3.5" />
              <span>Admin</span>
            </button>
            <button
              type="button"
              disabled={loading}
              onClick={() => handleQuickRole('pharmacist')}
              className="flex items-center justify-center gap-1.5 px-3 py-2 rounded-md border border-zinc-200 dark:border-zinc-800 hover:border-teal-600 text-xs font-semibold transition-colors"
            >
              <UserCheck className="w-3.5 h-3.5 text-teal-600" />
              <span>{t('Clinician', 'Pharmacien', 'صيدلي')}</span>
            </button>
          </div>
        </div>

        <div className="grid grid-cols-2 gap-1 p-1 rounded-md bg-zinc-100 dark:bg-zinc-900">
          <button
            type="button"
            onClick={() => {
              setMode('login');
              setError(null);
            }}
            className={`py-1.5 rounded text-xs font-semibold transition-colors ${
              mode === 'login'
                ? 'bg-white dark:bg-[#121215] text-zinc-900 dark:text-white shadow-2xs'
                : 'text-zinc-500'
            }`}
          >
            {t('Sign In', 'Connexion', 'دخول')}
          </button>
          <button
            type="button"
            onClick={() => {
              setMode('register');
              setError(null);
            }}
            className={`py-1.5 rounded text-xs font-semibold transition-colors ${
              mode === 'register'
                ? 'bg-white dark:bg-[#121215] text-zinc-900 dark:text-white shadow-2xs'
                : 'text-zinc-500'
            }`}
          >
            {t('Register', 'Inscription', 'حساب جديد')}
          </button>
        </div>

        {error && (
          <div className="rounded-md bg-red-50 border border-red-200 p-3 text-xs text-red-700">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-3.5">
          {mode === 'register' && (
            <div>
              <label className="block text-xs font-semibold mb-1">
                {t('Full Name', 'Nom complet', 'الاسم الكامل')}
              </label>
              <input
                type="text"
                required
                minLength={2}
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="Dr. Sara Benali"
                className="w-full px-3 py-2 rounded-md border border-zinc-200 dark:border-zinc-800 bg-[#FAFAFA] dark:bg-[#09090B] text-sm"
              />
            </div>
          )}

          <div>
            <label className="block text-xs font-semibold mb-1">Email</label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="pharmacist@pharmarag.ai"
              className="w-full px-3 py-2 rounded-md border border-zinc-200 dark:border-zinc-800 bg-[#FAFAFA] dark:bg-[#09090B] text-sm"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold mb-1">
              {t('Password', 'Mot de passe', 'كلمة المرور')}
            </label>
            <input
              type="password"
              required
              minLength={8}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••••••"
              className="w-full px-3 py-2 rounded-md border border-zinc-200 dark:border-zinc-800 bg-[#FAFAFA] dark:bg-[#09090B] text-sm"
            />
          </div>

          {mode === 'register' && (
            <div>
              <label className="block text-xs font-semibold mb-1">
                {t('Preferred Language', 'Langue préférée', 'اللغة المفضلة')}
              </label>
              <select
                value={prefLang}
                onChange={(e) => setPrefLang(e.target.value as Language)}
                className="w-full px-3 py-2 rounded-md border border-zinc-200 dark:border-zinc-800 bg-[#FAFAFA] dark:bg-[#09090B] text-sm"
              >
                <option value="fr">Français</option>
                <option value="en">English</option>
                <option value="ar">العربية</option>
              </select>
            </div>
          )}

          <button
            type="submit"
            disabled={loading}
            className="w-full py-2.5 rounded-md bg-teal-600 hover:bg-teal-700 text-white text-xs font-semibold flex items-center justify-center gap-2 disabled:opacity-50 transition-colors"
          >
            {loading ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : mode === 'login' ? (
              <UserCheck className="w-4 h-4" />
            ) : (
              <UserPlus className="w-4 h-4" />
            )}
            <span>
              {mode === 'login'
                ? t('Sign In', 'Se connecter', 'تسجيل الدخول')
                : t('Create Account', 'Créer le compte', 'إنشاء حساب')}
            </span>
          </button>
        </form>
      </div>
    </div>
  );
};
