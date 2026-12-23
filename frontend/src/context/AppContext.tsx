import React, { createContext, useContext, useEffect, useState } from 'react';
import { apiClient } from '../api/client';
import type { Language, User } from '../types';

interface AppContextValue {
  user: User | null;
  loadingAuth: boolean;
  darkMode: boolean;
  language: Language;
  compareIds: string[];
  setSession: (token: string, user: User) => void;
  logout: () => void;
  toggleDarkMode: () => void;
  setLanguage: (lang: Language) => void;
  toggleCompareMedication: (id: string) => void;
  clearCompare: () => void;
  t: (en: string, fr: string, ar: string) => string;
}

const AppContext = createContext<AppContextValue | undefined>(undefined);

export const AppProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [loadingAuth, setLoadingAuth] = useState<boolean>(true);
  const [darkMode, setDarkMode] = useState<boolean>(() => {
    return localStorage.getItem('pharmarag_theme') === 'dark';
  });
  const [language, setLanguageState] = useState<Language>(() => {
    const saved = localStorage.getItem('pharmarag_lang');
    return saved === 'fr' || saved === 'ar' ? saved : 'en';
  });
  const [compareIds, setCompareIds] = useState<string[]>([]);

  useEffect(() => {
    const root = document.documentElement;
    if (darkMode) {
      root.classList.add('dark');
      localStorage.setItem('pharmarag_theme', 'dark');
    } else {
      root.classList.remove('dark');
      localStorage.setItem('pharmarag_theme', 'light');
    }
  }, [darkMode]);

  useEffect(() => {
    document.documentElement.lang = language;
    document.documentElement.dir = language === 'ar' ? 'rtl' : 'ltr';
    localStorage.setItem('pharmarag_lang', language);
  }, [language]);

  useEffect(() => {
    const token = localStorage.getItem('pharmarag_token');
    if (!token) {
      setLoadingAuth(false);
      return;
    }
    apiClient
      .me()
      .then((profile) => {
        setUser(profile);
      })
      .catch(() => {
        localStorage.removeItem('pharmarag_token');
        setUser(null);
      })
      .finally(() => {
        setLoadingAuth(false);
      });
  }, []);

  const setSession = (token: string, nextUser: User) => {
    localStorage.setItem('pharmarag_token', token);
    setUser(nextUser);
    if (nextUser.preferred_language) {
      setLanguageState(nextUser.preferred_language);
    }
  };

  const logout = () => {
    localStorage.removeItem('pharmarag_token');
    setUser(null);
  };

  const toggleDarkMode = () => setDarkMode((prev) => !prev);
  const setLanguage = (lang: Language) => setLanguageState(lang);

  const toggleCompareMedication = (id: string) => {
    setCompareIds((prev) => {
      if (prev.includes(id)) return prev.filter((item) => item !== id);
      if (prev.length >= 3) return [...prev.slice(1), id];
      return [...prev, id];
    });
  };

  const clearCompare = () => setCompareIds([]);

  const t = (en: string, fr: string, ar: string): string => {
    if (language === 'fr') return fr;
    if (language === 'ar') return ar;
    return en;
  };

  return (
    <AppContext.Provider
      value={{
        user,
        loadingAuth,
        darkMode,
        language,
        compareIds,
        setSession,
        logout,
        toggleDarkMode,
        setLanguage,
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
