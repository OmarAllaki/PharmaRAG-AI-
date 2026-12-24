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
  clearCompare: () => void;
  t: (en: string, fr: string, ar?: string) => string;
}

const AppContext = createContext<AppContextValue | undefined>(undefined);

const DEFAULT_RECENT_SEARCHES = ['Ibuprofen', 'Amoxicillin', 'Omeprazole', 'Metformin'];

export const AppProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [loadingAuth, setLoadingAuth] = useState<boolean>(true);
  const [darkMode, setDarkModeState] = useState<boolean>(() => {
    return localStorage.getItem('medirag_theme') === 'dark';
  });
  const [language, setLanguageState] = useState<Language>(() => {
    const saved = localStorage.getItem('medirag_lang');
    if (saved === 'fr' || saved === 'en' || saved === 'ar') {
      return saved;
    }
    return 'fr';
  });
  const [defaultRetrievalMode, setDefaultRetrievalModeState] = useState<RetrievalMode>(() => {
    const saved = localStorage.getItem('medirag_retrieval_mode');
    if (saved === 'hybrid' || saved === 'semantic' || saved === 'keyword') {
      return saved;
    }
    return 'hybrid';
  });
  const [recentSearches, setRecentSearches] = useState<string[]>(() => {
    try {
      const raw = localStorage.getItem('medirag_recent_searches');
      if (raw) {
        const parsed = JSON.parse(raw);
        if (Array.isArray(parsed) && parsed.length > 0) return parsed.slice(0, 8);
      }
    } catch {
      // ignore
    }
    return DEFAULT_RECENT_SEARCHES;
  });
  const [compareIds, setCompareIds] = useState<string[]>([]);

  useEffect(() => {
    getOrCreateSessionId();
  }, []);

  useEffect(() => {
    const root = document.documentElement;
    if (darkMode) {
      root.classList.add('dark');
      localStorage.setItem('medirag_theme', 'dark');
    } else {
      root.classList.remove('dark');
      localStorage.setItem('medirag_theme', 'light');
    }
  }, [darkMode]);

  useEffect(() => {
    document.documentElement.lang = language;
    document.documentElement.dir = language === 'ar' ? 'rtl' : 'ltr';
    localStorage.setItem('medirag_lang', language);
  }, [language]);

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
        .then((profile) => {
          setUser(profile);
        })
        .catch(async () => {
          localStorage.removeItem('medirag_token');
          localStorage.removeItem('pharmarag_token');
          try {
            await activateDemoSession('admin');
          } catch {
            setUser(null);
          }
        })
        .finally(() => {
          setLoadingAuth(false);
        });
    } else {
      activateDemoSession('admin')
        .catch(() => {
          setUser(null);
        })
        .finally(() => {
          setLoadingAuth(false);
        });
    }
  }, []);

  const logout = () => {
    localStorage.removeItem('medirag_token');
    localStorage.removeItem('pharmarag_token');
    setUser(null);
  };

  const toggleDarkMode = () => setDarkModeState((prev) => !prev);
  const setDarkMode = (dark: boolean) => setDarkModeState(dark);
  const setLanguage = (lang: Language) => setLanguageState(lang);

  const setDefaultRetrievalMode = (mode: RetrievalMode) => {
    setDefaultRetrievalModeState(mode);
    localStorage.setItem('medirag_retrieval_mode', mode);
  };

  const addRecentSearch = (term: string) => {
    const cleaned = term.trim();
    if (cleaned.length < 2) return;
    setRecentSearches((prev) => {
      const deduped = [
        cleaned,
        ...prev.filter((item) => item.toLowerCase() !== cleaned.toLowerCase()),
      ].slice(0, 8);
      localStorage.setItem('medirag_recent_searches', JSON.stringify(deduped));
      return deduped;
    });
  };

  const clearRecentSearches = () => {
    setRecentSearches([]);
    localStorage.removeItem('medirag_recent_searches');
  };

  const toggleCompareMedication = (id: string) => {
    setCompareIds((prev) => {
      if (prev.includes(id)) return prev.filter((item) => item !== id);
      if (prev.length >= 2) return [prev[prev.length - 1], id];
      return [...prev, id];
    });
  };

  const clearCompare = () => setCompareIds([]);

  const t = (en: string, fr: string, ar?: string): string => {
    if (language === 'fr') return fr;
    if (language === 'ar') return ar ?? fr;
    return en;
  };

  return (
    <AppContext.Provider
      value={{
        user,
        loadingAuth,
        darkMode,
        language,
        defaultRetrievalMode,
        recentSearches,
        compareIds,
        setSession,
        activateDemoSession,
        logout,
        toggleDarkMode,
        setDarkMode,
        setLanguage,
        setDefaultRetrievalMode,
        addRecentSearch,
        clearRecentSearches,
        toggleCompareMedication,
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
