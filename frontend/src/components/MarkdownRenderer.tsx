import React from 'react';
import { isArabicText } from '../utils/clinicalDomains';

interface MarkdownRendererProps {
  content: string;
}

function renderInline(text: string): React.ReactNode[] {
  const regex = /(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`|\[Source\s+\d+\])/g;
  const parts = text.split(regex);

  return parts.map((part, idx) => {
    if (part.startsWith('**') && part.endsWith('**')) {
      return (
        <strong key={idx} className="font-semibold text-zinc-900 dark:text-zinc-100">
          {part.slice(2, -2)}
        </strong>
      );
    }
    if (part.startsWith('*') && part.endsWith('*')) {
      return (
        <em key={idx} className="italic text-zinc-700 dark:text-zinc-300">
          {part.slice(1, -1)}
        </em>
      );
    }
    if (part.startsWith('`') && part.endsWith('`')) {
      return (
        <code
          key={idx}
          className="px-1.5 py-0.5 rounded bg-zinc-100 dark:bg-zinc-800 text-zinc-800 dark:text-zinc-200 font-mono text-xs border border-zinc-200 dark:border-zinc-700"
        >
          {part.slice(1, -1)}
        </code>
      );
    }
    if (/^\[Source\s+\d+\]$/i.test(part)) {
      return (
        <span
          key={idx}
          dir="ltr"
          className="inline-flex items-center mx-0.5 px-1.5 py-0.5 rounded font-mono text-[10px] font-semibold bg-teal-50 text-teal-800 border border-teal-200 dark:bg-teal-950/70 dark:text-teal-300 dark:border-teal-800"
        >
          {part}
        </span>
      );
    }
    return <React.Fragment key={idx}>{part}</React.Fragment>;
  });
}

export const MarkdownRenderer: React.FC<MarkdownRendererProps> = ({ content }) => {
  const lines = (content || '').split('\n');
  const rtl = isArabicText(content);

  return (
    <div
      dir={rtl ? 'rtl' : undefined}
      className={`space-y-2 text-[13.5px] leading-relaxed text-zinc-700 dark:text-zinc-200 ${
        rtl ? 'text-right' : ''
      }`}
    >
      {lines.map((line, idx) => {
        const trimmed = line.trim();
        if (!trimmed) {
          return <div key={idx} className="h-1" />;
        }
        if (trimmed === '---') {
          return <hr key={idx} className="border-zinc-200 dark:border-zinc-800 my-2.5" />;
        }
        const headingMatch = trimmed.match(/^(#{1,6})\s+(.*)$/);
        if (headingMatch) {
          const level = headingMatch[1].length;
          const headingText = headingMatch[2];
          if (level <= 2) {
            return (
              <h2
                key={idx}
                className="text-base font-bold text-zinc-900 dark:text-zinc-100 pt-1.5"
              >
                {renderInline(headingText)}
              </h2>
            );
          }
          return (
            <h3
              key={idx}
              className="text-sm font-semibold text-teal-700 dark:text-teal-400 pt-1.5"
            >
              {renderInline(headingText)}
            </h3>
          );
        }
        if (trimmed.startsWith('> ')) {
          return (
            <blockquote
              key={idx}
              className="border-s-2 border-amber-500 bg-amber-50/70 dark:bg-amber-950/30 px-3 py-2 rounded-e text-xs text-amber-900 dark:text-amber-200"
            >
              {renderInline(trimmed.slice(2))}
            </blockquote>
          );
        }
        if (trimmed.startsWith('- ') || trimmed.startsWith('* ')) {
          return (
            <div key={idx} className="flex items-start gap-2 ps-1">
              <span className="mt-2 h-1.5 w-1.5 rounded-full bg-teal-600 dark:bg-teal-400 shrink-0" />
              <div className="flex-1">{renderInline(trimmed.slice(2))}</div>
            </div>
          );
        }
        if (/^\d+\.\s+/.test(trimmed)) {
          const match = trimmed.match(/^(\d+\.)\s+(.*)$/);
          return (
            <div key={idx} className="flex items-start gap-2 ps-1">
              <span className="font-mono text-xs font-semibold text-teal-700 dark:text-teal-400 shrink-0 mt-0.5">
                {match ? match[1] : '•'}
              </span>
              <div className="flex-1">{renderInline(match ? match[2] : trimmed)}</div>
            </div>
          );
        }
        return <p key={idx}>{renderInline(trimmed)}</p>;
      })}
    </div>
  );
};
