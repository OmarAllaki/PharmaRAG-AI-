import React, { useState } from 'react';
import type { SourceCitation } from '../types';
import { cleanNoticeTitle, translateSectionToFrench } from '../utils/clinicalDomains';

interface CitationDrawerProps {
  citations: SourceCitation[];
  responseLanguage?: string | null;
}

export const CitationDrawer: React.FC<CitationDrawerProps> = ({ citations }) => {
  const [open, setOpen] = useState<boolean>(false);

  if (!citations || citations.length === 0) return null;

  const count = citations.length;
  const label =
    count === 1
      ? "Voir l'extrait de la notice utilisée (1 source)"
      : `Voir les extraits des notices utilisées (${count} sources)`;

  return (
    <div className="pt-3 mt-3 border-t border-neutral-100">
      <button
        type="button"
        onClick={() => setOpen((p) => !p)}
        className="text-xs font-medium text-neutral-500 hover:text-neutral-900 underline underline-offset-4 transition-colors"
      >
        {open ? 'Masquer la notice utilisée' : label}
      </button>

      {open && (
        <div className="mt-3 space-y-2.5">
          {citations.map((cit, idx) => {
            const isPdf =
              cit.source_authority === 'LEAFLET' ||
              cit.source_authority === 'USER_PDF' ||
              cit.source_authority === 'UPLOADED_PDF';

            return (
              <div
                key={`${cit.chunk_id}-${idx}`}
                className="rounded border border-neutral-200 bg-[#FAF9F6] p-3 text-xs space-y-1"
              >
                <div className="flex flex-wrap items-center gap-1.5 text-neutral-700 font-medium">
                  <span>{cleanNoticeTitle(cit.document_title)}</span>
                  <span className="text-neutral-400">·</span>
                  <span className="text-neutral-500">
                    {translateSectionToFrench(cit.section_title)}
                  </span>
                  {isPdf && cit.page_number > 0 && (
                    <>
                      <span className="text-neutral-400">·</span>
                      <span className="text-neutral-600">(Page {cit.page_number})</span>
                    </>
                  )}
                </div>
                <p className="text-neutral-600 leading-relaxed">{cit.excerpt}</p>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};
