import React from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  ArrowRight,
  BookOpenCheck,
  Bot,
  Database,
  FileSearch,
  FileUp,
  GitCompare,
  Globe2,
  Pill,
  ShieldCheck,
  Sparkles,
} from 'lucide-react';
import { useApp } from '../context/AppContext';

export const LandingPage: React.FC = () => {
  const { t, user } = useApp();

  const features = [
    {
      icon: Bot,
      title: t('Grounded RAG AI Assistant', 'Assistant IA RAG Vérifié', 'مساعد ذكي موثق بتقنية RAG'),
      desc: t(
        'Natural language answers strictly anchored in official pharmaceutical documents with inline [Source N] citations and confidence scoring.',
        'Réponses ancrées exclusivement dans les notices officielles avec citations [Source N] et score de confiance.',
        'إجابات دقيقة مستندة حصرياً إلى الوثائق الرسمية مع استشهادات مرجعية ومؤشر موثوقية.'
      ),
      link: '/assistant',
    },
    {
      icon: Pill,
      title: t('Medication Monograph Search', 'Recherche de Médicaments', 'البحث في الموسوعة الدوائية'),
      desc: t(
        'Instant lookup by brand name, generic INN, or active ingredient across ANSM, EMA, FDA, WHO, and Moroccan MoH monographs.',
        'Recherche par nom commercial, DCI ou substance active à travers ANSM, EMA, FDA, OMS et DMP Maroc.',
        'بحث فوري بالاسم التجاري أو العلمي أو المادة الفعالة عبر الهيئات الدوائية المعتمدة.'
      ),
      link: '/medications',
    },
    {
      icon: FileUp,
      title: t('Document Intelligence & Upload', 'Ingestion PDF / DOCX / TXT', 'رفع وتحليل النشرات الدوائية'),
      desc: t(
        'Upload official leaflets to automatically extract active ingredients, dosages, contraindications, and index into pgvector.',
        'Importez vos notices PDF, DOCX ou TXT pour extraire posologies, contre-indications et indexer dans pgvector.',
        'ارفع ملفات PDF وDOCX وTXT لاستخراج المواد الفعالة والجرعات وموانع الاستعمال تلقائياً.'
      ),
      link: '/upload',
    },
    {
      icon: GitCompare,
      title: t('Clinical Medication Comparison', 'Comparaison Médicamenteuse', 'مقارنة الأدوية والتفاعلات'),
      desc: t(
        'Compare up to 3 medications side-by-side across indications, contraindications, adverse effects, and cross-interaction alerts.',
        'Comparez indications, contre-indications, effets indésirables et alertes d’interactions croisées.',
        'قارن بين الأدوية جنباً إلى جنب من حيث دواعي وموانع الاستعمال والأعراض الجانبية والتفاعلات.'
      ),
      link: '/compare',
    },
    {
      icon: FileSearch,
      title: t('Automated Leaflet Summarization', 'Synthèse Clinique Structurée', 'تلخيص سريري منظم للوثائق'),
      desc: t(
        'Generate structured executive summaries and JSON entity extractions in English, French, or Arabic.',
        'Générez des synthèses cliniques structurées en français, anglais ou arabe.',
        'إنشاء ملخصات سريرية منظمة باللغات العربية والفرنسية والإنجليزية.'
      ),
      link: '/summarize',
    },
    {
      icon: ShieldCheck,
      title: t('Multi-Layer Medical Safety System', 'Système de Sécurité Médicale', 'نظام أمان طبي متعدد الطبقات'),
      desc: t(
        'Emergency triage, treatment-advice blocking, dangerous interaction alerts, and post-generation dosage grounding verification.',
        'Détection d’urgence, blocage de prescription, alertes d’interactions et vérification stricte des dosages.',
        'رصد حالات الطوارئ، منع الوصفات غير المصرح بها، التنبيه للتفاعلات الخطيرة والتحقق من الجرعات.'
      ),
      link: '/assistant',
    },
  ];

  const authorities = [
    { code: 'ANSM', region: 'France', desc: 'Agence Nationale de Sécurité du Médicament' },
    { code: 'EMA', region: 'European Union', desc: 'European Medicines Agency (SmPC)' },
    { code: 'FDA', region: 'United States', desc: 'U.S. Food & Drug Administration (SPL)' },
    { code: 'WHO', region: 'Global', desc: 'World Health Organization Essential Medicines' },
    { code: 'MOROCCO_MOH', region: 'Morocco', desc: 'Ministère de la Santé — DMP Maroc' },
  ];

  return (
    <div className="space-y-10 animate-fade-in">
      {/* Hero Section */}
      <section className="relative overflow-hidden rounded-3xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 p-7 lg:p-12 shadow-sm">
        <div className="absolute -top-24 -end-24 w-80 h-80 rounded-full bg-gradient-to-br from-sky-400/20 to-teal-400/20 blur-3xl pointer-events-none" />
        <div className="relative max-w-3xl space-y-5">
          <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-full bg-sky-50 dark:bg-sky-950/60 border border-sky-200 dark:border-sky-800 text-sky-700 dark:text-teal-300 text-xs font-semibold">
            <Sparkles className="w-3.5 h-3.5" />
            {t(
              'Hybrid RAG Platform • PostgreSQL + pgvector • BM25 + Cross-Encoder Reranking',
              'Plateforme RAG Hybride • PostgreSQL + pgvector • BM25 + Reranking',
              'منصة الذكاء الاصطناعي الدوائي • البحث الهجين pgvector + BM25'
            )}
          </div>

          <h1 className="text-3xl sm:text-4xl lg:text-5xl font-extrabold tracking-tight text-slate-900 dark:text-white leading-tight">
            {t(
              'Trusted Pharmaceutical Intelligence, ',
              'L’Intelligence Pharmaceutique Fiable, ',
              'المعرفة الدوائية الموثوقة '
            )}
            <span className="bg-gradient-to-r from-sky-600 to-teal-500 bg-clip-text text-transparent">
              {t(
                'Zero Medical Hallucinations.',
                'Zéro Hallucination Médicale.',
                'بدون أي اختلاق للمعلومات الطبية.'
              )}
            </span>
          </h1>

          <p className="text-base text-slate-600 dark:text-slate-300 leading-relaxed">
            {t(
              'Search official medication monographs, upload PDF/DOCX/TXT pharmaceutical leaflets, compare treatments, and ask clinical questions in English, French, or Arabic—with traceable source citations on every answer.',
              'Recherchez des monographies officielles, importez vos notices PDF/DOCX/TXT, comparez les médicaments et posez vos questions en français, anglais ou arabe avec sources vérifiables.',
              'ابحث في النشرات الدوائية الرسمية، ارفع ملفات الأدوية، قارن بين العلاجات واطرح أسئلتك بالعربية أو الفرنسية أو الإنجليزية مع توثيق كامل للمصادر.'
            )}
          </p>

          <div className="flex flex-wrap items-center gap-3 pt-2">
            <Link
              to={user ? '/assistant' : '/auth'}
              className="inline-flex items-center gap-2 px-5 py-3 rounded-xl bg-gradient-to-r from-sky-600 to-teal-500 hover:from-sky-700 hover:to-teal-600 text-white font-semibold text-sm shadow-md shadow-sky-500/25 transition"
            >
              <Bot className="w-4 h-4" />
              {t('Launch AI Assistant', 'Ouvrir l’Assistant IA', 'ابدأ مع المساعد الذكي')}
              <ArrowRight className="w-4 h-4 rtl:rotate-180" />
            </Link>

            <Link
              to="/medications"
              className="inline-flex items-center gap-2 px-5 py-3 rounded-xl bg-slate-100 dark:bg-slate-800 hover:bg-slate-200 dark:hover:bg-slate-700 text-slate-800 dark:text-slate-100 font-semibold text-sm transition"
            >
              <Pill className="w-4 h-4 text-sky-600 dark:text-teal-400" />
              {t('Explore Medications', 'Explorer les Médicaments', 'تصفح الأدوية')}
            </Link>
          </div>
        </div>

        {/* RAG Pipeline Architecture Strip */}
        <div className="mt-10 pt-7 border-t border-slate-200/80 dark:border-slate-800 grid grid-cols-2 sm:grid-cols-4 gap-4">
          {[
            {
              icon: FileUp,
              step: '1. Ingestion',
              detail: 'PDF / DOCX / TXT + Clinical Entity Parser',
            },
            {
              icon: Database,
              step: '2. Vector Store',
              detail: 'Contextual Chunks + PostgreSQL pgvector',
            },
            {
              icon: Globe2,
              step: '3. Hybrid Retrieval',
              detail: 'Cosine Vector + BM25 RRF + Reranker',
            },
            {
              icon: BookOpenCheck,
              step: '4. Safe Generation',
              detail: 'Dosage Verifier + Inline [Source N] Citations',
            },
          ].map((stage, i) => {
            const Icon = stage.icon;
            return (
              <div
                key={i}
                className="rounded-2xl bg-slate-50 dark:bg-slate-950/70 p-3.5 border border-slate-200/70 dark:border-slate-800"
              >
                <div className="flex items-center gap-2 text-xs font-bold text-sky-700 dark:text-teal-300 mb-1">
                  <Icon className="w-4 h-4" />
                  {stage.step}
                </div>
                <p className="text-xs text-slate-600 dark:text-slate-400">{stage.detail}</p>
              </div>
            );
          })}
        </div>
      </section>

      {/* Feature Grid */}
      <section className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <Activity className="w-5 h-5 text-teal-500" />
            {t(
              'Core Pharmaceutical AI Capabilities',
              'Fonctionnalités Clés de la Plateforme',
              'القدرات الأساسية للمنصة الدوائية'
            )}
          </h2>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          {features.map((feat, idx) => {
            const Icon = feat.icon;
            return (
              <Link
                key={idx}
                to={feat.link}
                className="group rounded-2xl bg-white dark:bg-slate-900 p-5 border border-slate-200 dark:border-slate-800 hover:border-sky-400 dark:hover:border-teal-500 shadow-xs hover:shadow-md transition flex flex-col justify-between"
              >
                <div>
                  <div className="w-10 h-10 rounded-xl bg-sky-50 dark:bg-sky-950/60 text-sky-600 dark:text-teal-400 flex items-center justify-center mb-3.5 group-hover:scale-105 transition">
                    <Icon className="w-5 h-5" />
                  </div>
                  <h3 className="font-bold text-base text-slate-900 dark:text-white mb-1.5">
                    {feat.title}
                  </h3>
                  <p className="text-xs text-slate-600 dark:text-slate-400 leading-relaxed">
                    {feat.desc}
                  </p>
                </div>
                <div className="mt-4 text-xs font-semibold text-sky-600 dark:text-teal-400 flex items-center gap-1">
                  {t('Open Module', 'Accéder', 'فتح الوحدة')}
                  <ArrowRight className="w-3.5 h-3.5 rtl:rotate-180 group-hover:translate-x-1 transition" />
                </div>
              </Link>
            );
          })}
        </div>
      </section>

      {/* Supported Regulatory Authorities */}
      <section className="rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 p-6">
        <h2 className="text-base font-bold text-slate-900 dark:text-white mb-4">
          {t(
            'Recognized Pharmaceutical Reference Authorities',
            'Autorités Pharmaceutiques de Référence Supportées',
            'الهيئات والمراجع الدوائية الرسمية المدعومة'
          )}
        </h2>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
          {authorities.map((auth) => (
            <div
              key={auth.code}
              className="rounded-xl p-3.5 bg-slate-50 dark:bg-slate-950 border border-slate-200/80 dark:border-slate-800"
            >
              <div className="flex items-center justify-between mb-1">
                <span className="font-extrabold text-xs text-sky-700 dark:text-teal-300">
                  {auth.code}
                </span>
                <span className="text-[11px] text-slate-500">{auth.region}</span>
              </div>
              <p className="text-xs text-slate-600 dark:text-slate-400">{auth.desc}</p>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
};
