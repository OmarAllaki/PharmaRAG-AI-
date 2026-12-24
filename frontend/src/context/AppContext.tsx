import React, { createContext, useContext, useEffect, useState } from 'react';
import { apiClient, getOrCreateSessionId } from '../services/api';
import type { Language, RetrievalMode, User } from '../types';

interface AppContextValue {
  user: User | null;
  loadingAuth: boolean;
  darkMode: boolean;
  language: Language;
  defaultRetrievalMode: RetrievalMode;
  recentSearches: string[];
  compareIds: string[];
  setSession: (token: string, user: User) => void;
  activateDemoSession: (role?: 'admin' | 'pharmacist') => Promise<User>;
  logout: () => void;
  toggleDarkMode: () => void;
  setDarkMode: (dark: boolean) => void;
  setLanguage: (lang: Language) => void;
  setDefaultRetrievalMode: (mode: RetrievalMode) => void;
  addRecentSearch: (term: string) => void;
  clearRecentSearches: () => void;
  toggleCompareMedication: (id: string) => void;
  setComparePair: (firstId: string, secondId: string) => void;
  clearCompare: () => void;
  t: (_en: string, fr: string, _ar?: string) => string;
}

const AppContext = createContext<AppContextValue | undefined>(undefined);

export const AppProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [loadingAuth, setLoadingAuth] = useState<boolean>(true);
  const [recentSearches, setRecentSearches] = useState<string[]>([]);
  const [compareIds, setCompareIds] = useState<string[]>([]);

  useEffect(() => {
    getOrCreateSessionId();
    document.documentElement.classList.remove('dark');
    document.documentElement.lang = 'fr';
    document.documentElement.dir = 'ltr';
    localStorage.setItem('medirag_lang', 'fr');
    localStorage.setItem('medirag_theme', 'light');
  }, []);

  const setSession = (token: string, nextUser: User) => {
    localStorage.setItem('medirag_token', token);
    localStorage.setItem('pharmarag_token', token);
    setUser(nextUser);
  };

  const activateDemoSession = async (role: 'admin' | 'pharmacist' = 'admin'): Promise<User> => {
    try {
      const creds =
        role === 'admin'
          ? { email: 'admin@pharmarag.ai', password: 'PharmaAdmin2026!' }
          : { email: 'pharmacist@pharmarag.ai', password: 'PharmaDemo2026!' };
      const res = await apiClient.login(creds);
      setSession(res.access_token, res.user);
      return res.user;
    } catch {
      const fallback = await apiClient.login({
        email: 'pharmacist@pharmarag.ai',
        password: 'PharmaDemo2026!',
      });
      setSession(fallback.access_token, fallback.user);
      return fallback.user;
    }
  };

  useEffect(() => {
    const token =
      localStorage.getItem('medirag_token') || localStorage.getItem('pharmarag_token');
    if (token) {
      apiClient
        .me()
        .then((profile) => setUser(profile))
        .catch(async () => {
          localStorage.removeItem('medirag_token');
          localStorage.removeItem('pharmarag_token');
          try {
            await activateDemoSession('admin');
          } catch {
            setUser(null);
          }
        })
        .finally(() => setLoadingAuth(false));
    } else {
      activateDemoSession('admin')
        .catch(() => setUser(null))
        .finally(() => setLoadingAuth(false));
    }
  }, []);

  const logout = () => {
    localStorage.removeItem('medirag_token');
    localStorage.removeItem('pharmarag_token');
    setUser(null);
  };

  const addRecentSearch = (term: string) => {
    const cleaned = term.trim();
    if (cleaned.length < 2) return;
    setRecentSearches((prev) =>
      [cleaned, ...prev.filter((x) => x.toLowerCase() !== cleaned.toLowerCase())].slice(0, 6)
    );
  };

  const clearRecentSearches = () => setRecentSearches([]);

  const toggleCompareMedication = (id: string) => {
    setCompareIds((prev) => {
      if (prev.includes(id)) return prev.filter((item) => item !== id);
      if (prev.length >= 2) return [prev[prev.length - 1], id];
      return [...prev, id];
    });
  };

  const setComparePair = (firstId: string, secondId: string) => {
    const next = [firstId, secondId].filter(Boolean);
    setCompareIds(Array.from(new Set(next)));
  };

  const clearCompare = () => setCompareIds([]);

  const t = (_en: string, fr: string): string => fr;

  return (
    <AppContext.Provider
      value={{
        user,
        loadingAuth,
        darkMode: false,
        language: 'fr',
        defaultRetrievalMode: 'hybrid',
        recentSearches,
        compareIds,
        setSession,
        activateDemoSession,
        logout,
        toggleDarkMode: () => {},
        setDarkMode: () => {},
        setLanguage: () => {},
        setDefaultRetrievalMode: () => {},
        addRecentSearch,
        clearRecentSearches,
        toggleCompareMedication,
        setComparePair,
        clearCompare,
        t,
      }}
    >
      {children}
    </AppContext.Provider>
  );
};

export function useApp(): AppContextValue {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error('useApp must be used within AppProvider');
  return ctx;
}
