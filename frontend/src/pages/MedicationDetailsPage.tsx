import React, { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import {
  AlertCircle,
  AlertTriangle,
  ArrowLeft,
  Baby,
  Check,
  Clock,
  ExternalLink,
  FlaskConical,
  GitCompare,
  HeartPulse,
  Info,
  Loader2,
  MessageSquare,
  Send,
  ShieldAlert,
  Target,
} from 'lucide-react';
import { CitationDrawer } from '../components/CitationDrawer';
import { MarkdownRenderer } from '../components/MarkdownRenderer';
import { MedicationPhoto } from '../components/MedicationPhoto';
import { PipelineTraceCard } from '../components/PipelineTraceCard';
import { useApp } from '../context/AppContext';
import { apiClient } from '../services/api';
import type { ChatAskResponse, Medication } from '../types';
import {
  cleanPlainClinicalText,
  formatActiveIngredients,
  formatSimpleGenericName,
} from '../utils/clinicalDomains';

function formatIdValue(val?: string | string[] | unknown): string | null {
  if (!val) return null;
  if (Array.isArray(val)) return val.filter(Boolean).slice(0, 4).join(', ') || null;
  if (typeof val === 'string' && val.trim()) return val.trim();
  return null;
}

export const MedicationDetailsPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const { user, activateDemoSession, toggleCompareMedication, compareIds, t } = useApp();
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
      .catch((err) => setError(err instanceof Error ? err.message : 'Medicine not found'))
      .finally(() => setLoading(false));
  }, [id]);

  const askRagInline = async (promptText?: string) => {
    if (!medication) return;
    const q = (promptText ?? inlineQuestion).trim();
    if (!q || askingInline) return;

    setInlineError(null);
    setAskingInline(true);
    try {
      if (!user) {
        await activateDemoSession('admin');
      }
      const res = await apiClient.askChat({
        question: q,
        retrieval_mode: 'hybrid',
        kb_type: 'openfda',
        medication_id: medication.id,
      });
      setInlineResponse(res);
      if (!promptText) setInlineQuestion('');
    } catch (err) {
      setInlineError(err instanceof Error ? err.message : 'Query failed');
    } finally {
      setAskingInline(false);
    }
  };

  if (loading) {
    return (
      <div className="py-20 flex items-center justify-center gap-2 text-xs text-zinc-500">
        <Loader2 className="w-4 h-4 animate-spin text-teal-600" />
        <span>{t('Loading OpenFDA monograph...', 'Chargement de la monographie OpenFDA...', 'جاري التحميل...')}</span>
      </div>
    );
  }

  if (error || !medication) {
    return (
      <div className="rounded-lg bg-white dark:bg-[#121215] border border-zinc-200 dark:border-zinc-800 p-10 text-center space-y-3">
        <p className="font-bold text-red-600">{error || 'Medicine not found'}</p>
        <Link to="/medicines" className="text-xs font-semibold text-teal-600 hover:underline">
          {t('Back to Medicine Search', 'Retour au catalogue', 'العودة إلى البحث')}
        </Link>
      </div>
    );
  }

  const inCompare = compareIds.includes(medication.id);
  const pids = medication.product_identifiers || {};
  const setId = formatIdValue(pids.set_id) || medication.openfda_set_id || null;
  const rxcui = formatIdValue(pids.rxcui);
  const ndc = formatIdValue(pids.product_ndc);
  const unii = formatIdValue(pids.unii);
  const dailyMedUrl =
    formatIdValue(pids.dailymed_url) ||
    (medication.source_url && medication.source_url.startsWith('http')
      ? medication.source_url
      : null) ||
    (setId ? `https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=${setId}` : null);

  // All Section 2 & OpenFDA Monograph Fields
  const clinicalSections = [
    {
      key: 'purpose',
      title: t('Purpose', 'Rôle thérapeutique (Purpose)', 'الغرض الدوائي'),
      body: medication.purpose,
      icon: Target,
    },
    {
      key: 'indications',
      title: t('Indications & Usage', 'Indications & Usage', 'دواعي الاستعمال'),
      body: cleanPlainClinicalText(medication.indications),
      icon: Info,
    },
    {
      key: 'posology',
      title: t(
        'Dosage & Administration (FDA Reference)',
        'Posologie & Administration (Référence FDA)',
        'الجرعات وطريقة الإعطاء'
      ),
      body: medication.posology,
      icon: Clock,
    },
    {
      key: 'warnings',
      title: t('Warnings & Precautions', 'Mises en garde & Précautions', 'التحذيرات والاحتياطات'),
      body: medication.warnings_precautions,
      icon: AlertTriangle,
    },
    {
      key: 'contraindications',
      title: t('Contraindications', 'Contre-indications', 'موانع الاستعمال'),
      body: medication.contraindications,
      icon: ShieldAlert,
    },
    {
      key: 'adverse',
      title: t('Adverse Reactions', 'Effets indésirables (Adverse Reactions)', 'الأعراض الجانبية'),
      body: medication.side_effects,
      icon: HeartPulse,
    },
    {
      key: 'interactions',
      title: t('Drug Interactions', 'Interactions médicamenteuses', 'التفاعلات الدوائية'),
      body: medication.interactions,
      icon: GitCompare,
    },
    {
      key: 'pharmacology',
      title: t(
        'Clinical Pharmacology',
        'Pharmacologie clinique (Clinical Pharmacology)',
        'علم الأدوية السريري'
      ),
      body: medication.clinical_pharmacology,
      icon: FlaskConical,
    },
    ...(medication.pregnancy
      ? [
          {
            key: 'pregnancy',
            title: t('Pregnancy & Lactation', 'Grossesse & Allaitement', 'الحمل والرضاعة'),
            body: medication.pregnancy,
            icon: Baby,
          },
        ]
      : []),
    ...(medication.overdosage
      ? [
          {
            key: 'overdosage',
            title: t('Overdosage', 'Surdosage', 'الجرعة الزائدة'),
            body: medication.overdosage,
            icon: AlertCircle,
          },
        ]
      : []),
  ];

  const sampleQuestions = [
    t(
      `What are the main indications and contraindications of ${medication.brand_name}?`,
      `Quelles sont les indications et contre-indications de ${medication.brand_name} ?`,
      `ما هي دواعي وموانع استعمال ${medication.brand_name}؟`
    ),
    t(
      `What drug interactions and warnings are documented for ${medication.brand_name}?`,
      `Quelles interactions et mises en garde figurent dans la notice de ${medication.brand_name} ?`,
      `ما هي التفاعلات الدوائية والتحذيرات الموثقة لدواء ${medication.brand_name}؟`
    ),
  ];

  return (
    <div className="space-y-5">
      <Link
        to="/medicines"
        className="inline-flex items-center gap-1.5 text-xs font-semibold text-zinc-500 hover:text-teal-600"
      >
        <ArrowLeft className="w-3.5 h-3.5 rtl:rotate-180" />
        <span>{t('Back to Medicine Search', 'Retour à la recherche', 'العودة إلى البحث')}</span>
      </Link>

      {/* Top Monograph Header Card */}
      <section className="rounded-lg bg-white dark:bg-[#121215] border border-zinc-200 dark:border-zinc-800 p-6 space-y-5">
        <div className="flex flex-col md:flex-row gap-6 items-start">
          <div className="w-full md:w-56 shrink-0 rounded-md overflow-hidden border border-zinc-200 dark:border-zinc-800 bg-zinc-50">
            <MedicationPhoto
              medication={medication}
              className="w-full h-44 object-cover bg-zinc-50"
            />
          </div>

          <div className="flex-1 space-y-3.5 min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <span className="px-2 py-0.5 rounded font-mono text-[10px] font-semibold bg-teal-50 text-teal-800 border border-teal-200 dark:bg-teal-950/60 dark:text-teal-300 dark:border-teal-800">
                US OpenFDA Official Label ({medication.primary_source_authority || 'OPENFDA_US'})
              </span>
              {dailyMedUrl && (
                <a
                  href={dailyMedUrl}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1 font-mono text-[11px] text-teal-600 dark:text-teal-400 hover:underline"
                >
                  <span>DailyMed Official Label</span>
                  <ExternalLink className="w-3 h-3" />
                </a>
              )}
            </div>

            <div>
              <h1 className="text-2xl sm:text-3xl font-bold text-zinc-900 dark:text-zinc-100">
                {medication.brand_name}
              </h1>
              <p className="text-sm font-medium text-teal-700 dark:text-teal-400 mt-0.5">
                {t('Generic Name:', 'Dénomination générique :', 'الاسم العلمي:')}{' '}
                {formatSimpleGenericName(medication)}
              </p>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 text-xs">
              <div className="rounded-md bg-[#FAFAFA] dark:bg-[#09090B] border border-zinc-200 dark:border-zinc-800 p-2.5">
                <span className="text-zinc-400 block">
                  {t('Active Ingredients', 'Substances actives', 'المواد الفعالة')}
                </span>
                <strong className="text-zinc-900 dark:text-zinc-100">
                  {formatActiveIngredients(medication.active_ingredients) ||
                    formatSimpleGenericName(medication)}
                </strong>
              </div>

              <div className="rounded-md bg-[#FAFAFA] dark:bg-[#09090B] border border-zinc-200 dark:border-zinc-800 p-2.5">
                <span className="text-zinc-400 block">
                  {t('Pharmacological Class / Form', 'Classe / Forme', 'الفئة / الشكل')}
                </span>
                <strong className="text-zinc-900 dark:text-zinc-100">
                  {medication.therapeutic_class}
                </strong>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <Link
                to={`/chat?med=${medication.id}&kb=openfda&q=${encodeURIComponent(
                  t(
                    `Summarize the indications, dosage, warnings, and interactions of ${medication.brand_name}.`,
                    `Résume les indications, la posologie, les mises en garde et les interactions de ${medication.brand_name}.`,
                    `لخص دواعي الاستعمال والجرعات والتحذيرات لدواء ${medication.brand_name}.`
                  )
                )}&autostart=1`}
                className="inline-flex items-center gap-2 px-4 py-2 rounded-md bg-zinc-900 hover:bg-zinc-800 dark:bg-teal-600 dark:hover:bg-teal-500 text-white text-xs font-semibold transition-colors"
              >
                <MessageSquare className="w-3.5 h-3.5" />
                <span>
                  {t(
                    'Ask MediRAG about this medicine',
                    'Interroger MediRAG sur ce médicament',
                    'اسأل MediRAG عن هذا الدواء'
                  )}
                </span>
              </Link>

              <button
                type="button"
                onClick={() => {
                  if (!inCompare) toggleCompareMedication(medication.id);
                  if (compareIds.length >= 1 && !inCompare) navigate('/compare');
                }}
                className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded-md border text-xs font-semibold transition-colors ${
                  inCompare
                    ? 'bg-teal-50 text-teal-800 border-teal-200 dark:bg-teal-950 dark:text-teal-300'
                    : 'border-zinc-200 dark:border-zinc-800 hover:border-teal-600'
                }`}
              >
                {inCompare ? <Check className="w-3.5 h-3.5" /> : <GitCompare className="w-3.5 h-3.5" />}
                <span>{inCompare ? t('Selected', 'Sélectionné', 'محدد') : t('Compare', 'Comparer', 'قارن')}</span>
              </button>
            </div>
          </div>
        </div>

        {/* Product Identifiers Strip (Set ID, RxNorm RxCUI, NDC, UNII) */}
        <div
          dir="ltr"
          className="pt-4 border-t border-zinc-200 dark:border-zinc-800 grid grid-cols-2 sm:grid-cols-4 gap-2.5 font-mono text-[11px] text-left"
        >
          <div className="rounded bg-[#FAFAFA] dark:bg-[#09090B] border border-zinc-200 dark:border-zinc-800 p-2">
            <span className="text-[10px] text-zinc-400 block">FDA SPL SET ID</span>
            <span className="text-zinc-800 dark:text-zinc-200 break-all">{setId || 'N/A'}</span>
          </div>
          <div className="rounded bg-[#FAFAFA] dark:bg-[#09090B] border border-zinc-200 dark:border-zinc-800 p-2">
            <span className="text-[10px] text-zinc-400 block">RXNORM RXCUI</span>
            <span className="text-zinc-800 dark:text-zinc-200">{rxcui || 'Not mapped'}</span>
          </div>
          <div className="rounded bg-[#FAFAFA] dark:bg-[#09090B] border border-zinc-200 dark:border-zinc-800 p-2">
            <span className="text-[10px] text-zinc-400 block">PRODUCT NDC</span>
            <span className="text-zinc-800 dark:text-zinc-200">{ndc || 'Not specified'}</span>
          </div>
          <div className="rounded bg-[#FAFAFA] dark:bg-[#09090B] border border-zinc-200 dark:border-zinc-800 p-2">
            <span className="text-[10px] text-zinc-400 block">UNII / RETRIEVED</span>
            <span className="text-zinc-800 dark:text-zinc-200 truncate block">
              {unii ||
                (medication.retrieved_at
                  ? new Date(medication.retrieved_at).toLocaleDateString()
                  : 'OpenFDA US')}
            </span>
          </div>
        </div>
      </section>

      {/* Clinical Monograph Sections Grid */}
      <section className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {clinicalSections.map((sec) => {
          const Icon = sec.icon;
          const hasText = Boolean(sec.body && sec.body.trim());
          return (
            <div
              key={sec.key}
              className="rounded-lg bg-white dark:bg-[#121215] border border-zinc-200 dark:border-zinc-800 p-5 space-y-2.5"
            >
              <h2 className="text-sm font-bold text-zinc-900 dark:text-zinc-100 flex items-center gap-2">
                <Icon className="w-4 h-4 text-teal-600 dark:text-teal-400 shrink-0" />
                <span>{sec.title}</span>
              </h2>

              {hasText ? (
                <p className="text-xs text-zinc-600 dark:text-zinc-300 leading-relaxed whitespace-pre-line max-h-60 overflow-y-auto pe-1">
                  {sec.body}
                </p>
              ) : (
                <div className="rounded-md bg-zinc-50 dark:bg-[#09090B] border border-dashed border-zinc-200 dark:border-zinc-800 px-3 py-2 text-xs text-zinc-500 flex items-center gap-2">
                  <AlertCircle className="w-3.5 h-3.5 shrink-0" />
                  <span>
                    {t(
                      'Not specified in official US FDA SPL label.',
                      'Non renseigné dans la notice officielle US FDA SPL.',
                      'غير محدد في النشرة الرسمية لهيئة الغذاء والدواء الأمريكية.'
                    )}
                  </span>
                </div>
              )}
            </div>
          );
        })}
      </section>

      {/* Inline Scoped RAG Question Panel */}
      <section className="rounded-lg bg-white dark:bg-[#121215] border border-zinc-200 dark:border-zinc-800 p-6 space-y-4">
        <div>
          <h2 className="text-base font-bold text-zinc-900 dark:text-zinc-100">
            {t(
              `Ask MediRAG Scoped to ${medication.brand_name}`,
              `Poser une Question Ciblée sur ${medication.brand_name}`,
              `اطرح سؤالاً مخصصاً حول ${medication.brand_name}`
            )}
          </h2>
          <p className="text-xs text-zinc-500 mt-0.5">
            {t(
              'Retrieves passages strictly from this medicine’s indexed OpenFDA chunks.',
              'Recherche hybride restreinte exclusivement aux segments OpenFDA de ce médicament.',
              'يسترجع المعلومات حصرياً من مقاطع OpenFDA الخاصة بهذا الدواء.'
            )}
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          {sampleQuestions.map((sq, idx) => (
            <button
              key={idx}
              type="button"
              disabled={askingInline}
              onClick={() => askRagInline(sq)}
              className="px-3 py-1.5 rounded-md border border-zinc-200 dark:border-zinc-800 bg-[#FAFAFA] dark:bg-[#09090B] hover:border-teal-600 text-xs font-medium transition-colors"
            >
              {sq}
            </button>
          ))}
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            askRagInline();
          }}
          className="flex flex-col sm:flex-row gap-2"
        >
          <input
            type="text"
            value={inlineQuestion}
            onChange={(e) => setInlineQuestion(e.target.value)}
            disabled={askingInline}
            placeholder={t(
              `Ask about ${medication.brand_name} in EN, FR, or AR...`,
              `Question sur ${medication.brand_name} (FR, EN ou AR)...`,
              `اسأل عن ${medication.brand_name}...`
            )}
            className="flex-1 px-3.5 py-2 rounded-md border border-zinc-200 dark:border-zinc-800 bg-[#FAFAFA] dark:bg-[#09090B] text-sm focus:outline-none focus:border-teal-600"
          />
          <button
            type="submit"
            disabled={askingInline || !inlineQuestion.trim()}
            className="px-4 py-2 rounded-md bg-teal-600 hover:bg-teal-700 text-white text-xs font-semibold inline-flex items-center justify-center gap-2 disabled:opacity-50 transition-colors"
          >
            {askingInline ? <Loader2 className="w-4 h-4 animate-spin" /> : <Send className="w-3.5 h-3.5" />}
            <span>{t('Ask MediRAG', 'Interroger', 'إرسال')}</span>
          </button>
        </form>

        {inlineError && (
          <div className="p-3 rounded-md bg-red-50 border border-red-200 text-xs text-red-700">
            {inlineError}
          </div>
        )}

        {inlineResponse && (
          <div className="rounded-md bg-[#FAFAFA] dark:bg-[#09090B] border border-zinc-200 dark:border-zinc-800 p-4 space-y-3">
            <MarkdownRenderer content={inlineResponse.answer} />
            <PipelineTraceCard
              trace={inlineResponse.pipeline_trace}
              latencyMs={inlineResponse.latency_ms}
              confidenceScore={inlineResponse.confidence_score}
              citationsCount={inlineResponse.citations?.length ?? 0}
            />
            <CitationDrawer
              citations={inlineResponse.citations}
              responseLanguage={inlineResponse.detected_language || inlineResponse.language}
            />
          </div>
        )}
      </section>
    </div>
  );
};
