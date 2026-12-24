import React from 'react';
import { Link, useLocation } from 'react-router-dom';

export const SidebarLayout: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const location = useLocation();

  const links = [
    {
      to: '/',
      label: 'Médicaments',
      active:
        location.pathname === '/' ||
        location.pathname.startsWith('/medicines') ||
        location.pathname.startsWith('/drugs') ||
        location.pathname.startsWith('/medications') ||
        location.pathname.startsWith('/dashboard'),
    },
    {
      to: '/chat',
      label: 'Poser une question',
      active:
        location.pathname.startsWith('/chat') ||
        location.pathname.startsWith('/assistant') ||
        location.pathname.startsWith('/history'),
    },
    {
      to: '/documents',
      label: 'Analyser un PDF',
      active:
        location.pathname.startsWith('/documents') ||
        location.pathname.startsWith('/pdf-analysis') ||
        location.pathname.startsWith('/upload') ||
        location.pathname.startsWith('/summarize'),
    },
    {
      to: '/compare',
      label: 'Comparer',
      active: location.pathname.startsWith('/compare'),
    },
  ];

  return (
    <div className="min-h-screen flex flex-col bg-[#FAF9F6] text-neutral-900">
      {/* Classic Human Horizontal Header */}
      <header className="bg-white border-b border-neutral-200">
        <div className="max-w-4xl mx-auto px-5 min-h-[56px] py-2 flex flex-wrap items-center justify-between gap-4">
          <Link
            to="/"
            className="text-[17px] font-semibold tracking-tight text-neutral-900 hover:text-neutral-700"
          >
            MediGuide
          </Link>

          <nav className="flex flex-wrap items-center gap-5 sm:gap-7 text-sm">
            {links.map((link) => (
              <Link
                key={link.to}
                to={link.to}
                className={`py-1 transition-colors ${
                  link.active
                    ? 'text-neutral-900 font-medium border-b-2 border-neutral-900'
                    : 'text-neutral-600 hover:text-neutral-900'
                }`}
              >
                {link.label}
              </Link>
            ))}
          </nav>
        </div>
      </header>

      {/* Main Content */}
      <main className="flex-1 w-full">{children}</main>

      {/* Subtle 1-Line Educational Footer */}
      <footer className="border-t border-neutral-200 bg-white mt-14">
        <div className="max-w-4xl mx-auto px-5 py-4 text-center text-xs text-neutral-500">
          Information issue des notices officielles à titre éducatif — ne remplace pas l’avis d’un
          médecin ou d’un pharmacien.
        </div>
      </footer>
    </div>
  );
};
