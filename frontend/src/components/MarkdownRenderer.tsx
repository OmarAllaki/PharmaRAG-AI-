import React from 'react';

interface MarkdownRendererProps {
  content: string;
}

function renderInline(text: string): React.ReactNode[] {
  const cleaned = text.replace(/\s*\[Source\s+\d+\]/gi, '');
  const regex = /(\*\*[^*]+\*\*|\*[^*]+\*)/g;
  const parts = cleaned.split(regex);

  return parts.map((part, idx) => {
    if (part.startsWith('**') && part.endsWith('**')) {
      return (
        <strong key={idx} className="font-semibold text-neutral-900">
          {part.slice(2, -2)}
        </strong>
      );
    }
    if (part.startsWith('*') && part.endsWith('*')) {
      return (
        <em key={idx} className="italic text-neutral-700">
          {part.slice(1, -1)}
        </em>
      );
    }
    return <React.Fragment key={idx}>{part}</React.Fragment>;
  });
}

export const MarkdownRenderer: React.FC<MarkdownRendererProps> = ({ content }) => {
  const lines = (content || '').split('\n');

  return (
    <div className="space-y-2.5 text-[15px] leading-relaxed text-neutral-800">
      {lines.map((line, idx) => {
        const trimmed = line.trim();
        if (!trimmed) {
          return <div key={idx} className="h-0.5" />;
        }
        if (trimmed === '---') {
          return <hr key={idx} className="border-neutral-200 my-3" />;
        }
        const headingMatch = trimmed.match(/^(#{1,6})\s+(.*)$/);
        if (headingMatch) {
          return (
            <h3 key={idx} className="text-[15px] font-semibold text-neutral-900 pt-2">
              {renderInline(headingMatch[2])}
            </h3>
          );
        }
        if (trimmed.startsWith('> ')) {
          return (
            <blockquote
              key={idx}
              className="border-l-2 border-neutral-300 pl-3.5 py-0.5 text-sm text-neutral-600"
            >
              {renderInline(trimmed.slice(2))}
            </blockquote>
          );
        }
        if (trimmed.startsWith('- ') || trimmed.startsWith('* ')) {
          return (
            <div key={idx} className="flex items-start gap-2.5">
              <span className="mt-2.5 h-1 w-1 rounded-full bg-neutral-500 shrink-0" />
              <div className="flex-1">{renderInline(trimmed.slice(2))}</div>
            </div>
          );
        }
        if (/^\d+\.\s+/.test(trimmed)) {
          const match = trimmed.match(/^(\d+\.)\s+(.*)$/);
          return (
            <div key={idx} className="flex items-start gap-2">
              <span className="font-medium text-neutral-700 shrink-0">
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
