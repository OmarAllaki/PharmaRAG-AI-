import React, { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { CitationDrawer } from '../components/CitationDrawer';
import { MarkdownRenderer } from '../components/MarkdownRenderer';
import { MedicationPhoto } from '../components/MedicationPhoto';
import { useApp } from '../context/AppContext';
import { apiClient } from '../services/api';
import type { ChatAskResponse, Medication } from '../types';
import {
  cleanPlainClinicalText,
  formatSimpleGenericName,
  getFrenchCategoryLabel,
} from '../utils/clinicalDomains';

export const MedicationDetailsPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const { user, activateDemoSession, toggleCompareMedication, compareIds } = useApp();
  const navigate = useNavigate();

  const [medication, setMedication] = useState<Medication | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [inlineQuestion, setInlineQuestion] = useState<string>('');
  const [askingInline, setAskingInline] = useState<boolean>(false);
  const [inlineResponse, setInlineResponse] = useState<ChatAskResponse | null>(null);
  const [inlineError, setInlineError] = useState<string | null>(null);

  useEffect(() => {
    if (!id) return;
    setLoading(true);
    setInlineResponse(null);
    setInlineError(null);
    apiClient
      .getMedicine(id)
      .then(setMedication)
      .catch(() => setError('Cette notice est introuvable.'))
      .finally(() => setLoading(false));
  }, [id]);

  const handleInlineAsk = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!medication || !inlineQuestion.trim() || askingInline) return;

    setInlineError(null);
    setAskingInline(true);
    try {
      if (!user) {
        await activateDemoSession('admin');
      }
      const res = await apiClient.askChat({
        question: inlineQuestion.trim(),
        language: 'fr',
        retrieval_mode: 'hybrid',
        kb_type: 'openfda',
        medication_id: medication.id,
      });
      setInlineResponse(res);
      setInlineQuestion('');
    } catch {
      setInlineError('Impossible d’obtenir une réponse pour le moment.');
    } finally {
      setAskingInline(false);
    }
  };

  if (loading) {
    return (
      <div className="max-w-3xl mx-auto px-5 py-12 text-sm text-neutral-500">
        Chargement de la notice...
      </div>
    );
  }

  if (error || !medication) {
    return (
      <div className="max-w-3xl mx-auto px-5 py-12 space-y-3">
        <p className="text-sm font-medium text-red-700">{error || 'Notice introuvable.'}</p>
        <Link to="/" className="text-sm text-neutral-700 underline underline-offset-4">
          ← Retour aux médicaments
        </Link>
      </div>
    );
  }

  const usageText = [
    medication.purpose?.trim(),
    cleanPlainClinicalText(medication.indications),
  ]
    .filter(Boolean)
    .filter((val, idx, arr) => idx === 0 || val !== arr[0])
    .join('\n\n');

  const precautionsAndInteractions = [
    medication.warnings_precautions?.trim(),
    medication.interactions?.trim(),
  ]
    .filter(Boolean)
    .join('\n\n');

  const sections = [
    {
      title: 'À quoi sert ce médicament ?',
      body: usageText,
    },
    {
      title: 'Comment le prendre (posologie habituelle)',
      body: medication.posology,
    },
    {
      title: 'Quand ne pas l’utiliser',
      body: medication.contraindications,
    },
    {
      title: 'Précautions et interactions',
      body: precautionsAndInteractions,
    },
    {
      title: 'Effets indésirables possibles',
      body: medication.side_effects,
    },
    ...(medication.pregnancy && medication.pregnancy.trim()
      ? [
          {
            title: 'Grossesse et allaitement',
            body: medication.pregnancy,
          },
        ]
      : []),
  ];

  return (
    <div className="max-w-3xl mx-auto px-5 py-8 space-y-6">
      <div>
        <Link
          to="/"
          className="text-sm text-neutral-600 hover:text-neutral-900 transition-colors"
        >
          ← Retour aux médicaments
        </Link>
      </div>

      {/* Notice Header */}
      <section className="bg-white border border-neutral-200 rounded-md p-6 flex flex-col sm:flex-row sm:items-start justify-between gap-6">
        <div className="space-y-3 flex-1">
          <div className="space-y-1">
            <span className="text-xs text-neutral-500">{getFrenchCategoryLabel(medication)}</span>
            <h1 className="text-2xl font-semibold text-neutral-900 tracking-tight">
              {medication.brand_name}
            </h1>
            <p className="text-sm text-neutral-600">
              Principe actif :{' '}
              <span className="text-neutral-900 font-medium">
                {formatSimpleGenericName(medication)}
              </span>
            </p>
            {medication.dosage_forms && (
              <p className="text-xs text-neutral-500">Forme : {medication.dosage_forms}</p>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2.5 pt-1">
            <Link
              to={`/chat?med=${medication.id}&q=${encodeURIComponent(
                `À quoi sert ${medication.brand_name} et quelles sont ses précautions ?`
              )}&autostart=1`}
              className="px-4 py-2 rounded bg-neutral-900 hover:bg-neutral-800 text-white text-xs font-medium transition-colors"
            >
              Poser une question sur ce médicament
            </Link>

            <button
              type="button"
              onClick={() => {
                if (!compareIds.includes(medication.id)) {
                  toggleCompareMedication(medication.id);
                }
                navigate('/compare');
              }}
              className="px-3.5 py-2 rounded border border-neutral-300 hover:border-neutral-500 text-neutral-700 text-xs font-medium transition-colors"
            >
              Comparer
            </button>
          </div>
        </div>

        <MedicationPhoto
          medication={medication}
          className="w-28 h-28 rounded object-cover shrink-0 border border-neutral-200"
        />
      </section>

      {/* Single Clean Reading Sheet */}
      <article className="bg-white border border-neutral-200 rounded-md divide-y divide-neutral-200">
        {sections.map((sec, idx) => (
          <section key={idx} className="p-6 space-y-2">
            <h2 className="text-base font-semibold text-neutral-900">{sec.title}</h2>
            <p className="text-sm text-neutral-700 leading-relaxed whitespace-pre-line">
              {sec.body && sec.body.trim()
                ? sec.body
                : 'Aucune mention particulière dans la notice disponible.'}
            </p>
          </section>
        ))}
      </article>

      {/* Inline Question on This Notice */}
      <section className="bg-white border border-neutral-200 rounded-md p-6 space-y-4">
        <div className="space-y-1">
          <h2 className="text-base font-semibold text-neutral-900">
            Une question sur cette notice ?
          </h2>
          <p className="text-xs text-neutral-500">
            Posez une question précise sur {medication.brand_name} (posologie, contre-indications,
            interactions...).
          </p>
        </div>

        <form onSubmit={handleInlineAsk} className="flex flex-col sm:flex-row gap-2">
          <input
            type="text"
            value={inlineQuestion}
            onChange={(e) => setInlineQuestion(e.target.value)}
            disabled={askingInline}
            placeholder={`Ex : Peut-on prendre ${medication.brand_name} pendant les repas ?`}
            className="flex-1 px-3.5 py-2 rounded border border-neutral-300 bg-white text-sm text-neutral-900 placeholder:text-neutral-400 focus:outline-none focus:border-neutral-900"
          />
          <button
            type="submit"
            disabled={askingInline || !inlineQuestion.trim()}
            className="px-4 py-2 rounded bg-neutral-900 hover:bg-neutral-800 text-white text-xs font-medium disabled:opacity-45 transition-colors"
          >
            {askingInline ? 'Recherche...' : 'Envoyer'}
          </button>
        </form>

        {inlineError && <p className="text-xs text-red-700">{inlineError}</p>}

        {inlineResponse && (
          <div className="pt-3 border-t border-neutral-200 space-y-2">
            <p className="text-xs font-medium text-neutral-500">{inlineResponse.question}</p>
            <MarkdownRenderer content={inlineResponse.answer} />
            <CitationDrawer citations={inlineResponse.citations} />
          </div>
        )}
      </section>
    </div>
  );
};
