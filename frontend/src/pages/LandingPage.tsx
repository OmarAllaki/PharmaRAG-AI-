import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  Cpu,
  Database,
  FileUp,
  Filter,
  Globe,
  LayoutDashboard,
  MessageSquare,
  Pill,
  Settings,
  ShieldCheck,
} from 'lucide-react';
import { useApp } from '../context/AppContext';
import { apiClient } from '../services/api';

export const LandingPage: React.FC = () => {
  const { t } = useApp();
  const [medicineCount, setMedicineCount] = useState<number | null>(null);

  useEffect(() => {
    apiClient
      .getMedicines()
      .then((meds) => setMedicineCount(meds.length))
      .catch(() => {});
  }, []);

  const ragFlow = [
    {
      step: '01',
      icon: Globe,
      title: 'OpenFDA API + PDFs',
      desc: t(
        'Ingests 200+ real U.S. FDA SPL drug labels (12 clinical fields + RxNorm/DailyMed IDs) alongside isolated user PDFs.',
        'Ingère 200+ vraies notices officielles US FDA (12 champs cliniques + identifiants RxNorm/DailyMed) et vos PDF isolés.',
        'استيراد أكثر من 200 نشرة دوائية رسمية من هيئة الغذاء والدواء الأمريكية (OpenFDA) بالإضافة إلى ملفات PDF.'
      ),
    },
    {
      step: '02',
      icon: FileUp,
      title: t('Section Chunker', 'Découpage par Section', 'التقسيم الدلالي'),
      desc: t(
        'Normalizes SPL markup and splits notices by clinical section & PDF page number without losing drug provenance.',
        'Nettoie le balisage SPL et découpe les notices par rubrique clinique et numéro de page PDF.',
        'تنظيف النصوص وتقسيم النشرات حسب الأقسام السريرية وأرقام صفحات PDF.'
      ),
    },
    {
      step: '03',
      icon: Cpu,
      title: 'BGE-M3 Embeddings',
      desc: t(
        'Encodes pharmaceutical passages and multilingual queries (FR / EN / AR) into dense semantic vectors.',
        'Vectorise les passages pharmaceutiques et les questions multilingues (FR / EN / AR) via BAAI/bge-m3.',
        'تحويل النصوص الدوائية والأسئلة متعددة اللغات (FR / EN / AR) إلى متجهات دلالية.'
      ),
    },
    {
      step: '04',
      icon: Database,
      title: 'PostgreSQL + pgvector',
      desc: t(
        'Persists vectors, source metadata, original language tags, and user/session-isolated PDF chunks.',
        'Stocke les vecteurs, métadonnées sources, langue originale et documents PDF isolés par session.',
        'تخزين المتجهات والبيانات الوصفية وملفات PDF المعزولة لكل مستخدم في PostgreSQL + pgvector.'
      ),
    },
    {
      step: '05',
      icon: Filter,
      title: 'Hybrid BM25 + Reranker',
      desc: t(
        'Fuses dense vector search with lexical BM25 (RRF) and re-scores top passages with BAAI/bge-reranker-v2-m3.',
        'Fusionne recherche vectorielle + BM25 lexical (RRF) puis reclasse via BAAI/bge-reranker-v2-m3.',
        'دمج البحث المتجهي مع البحث المعجمي BM25 وإعادة ترتيب النتائج بأعلى دقة.'
      ),
    },
    {
      step: '06',
      icon: ShieldCheck,
      title: 'Ollama Llama 3 & Safety',
      desc: t(
        'Synthesizes answers in the user’s language with [Source N] citations, page numbers, and interaction-uncertainty guards.',
        'Génère la réponse dans la langue détectée via Ollama Llama 3 avec citations [Source N] et garde-fous médicaux.',
        'توليد الإجابة بلغة السؤال عبر Ollama Llama 3 مع توثيق المصادر وضوابط السلامة الدوائية.'
      ),
    },
  ];

  const capabilities = [
    {
      icon: MessageSquare,
      title: t('Multilingual RAG Chat', 'Chat Pharmaceutique Multilingue', 'محادثة دوائية متعددة اللغات'),
      desc: t(
        'Auto-detects French, English, or Arabic questions and cites verbatim US FDA sections & DailyMed links.',
        'Détecte automatiquement le français, l’anglais ou l’arabe et cite les sections exactes OpenFDA & DailyMed.',
        'يكتشف تلقائياً العربية أو الفرنسية أو الإنجليزية مع توثيق الأقسام الرسمية.'
      ),
      to: '/chat',
    },
    {
      icon: Pill,
      title: t('200+ OpenFDA Monographs', 'Catalogue 200+ Notices OpenFDA', 'أكثر من 200 دواء من OpenFDA'),
      desc: t(
        'Explore Purpose, Indications, Dosage, Warnings, Contraindications, Interactions, Clinical Pharmacology & RxNorm IDs.',
        'Explorez Rôle, Indications, Posologie, Mises en garde, Contre-indications, Pharmacologie clinique & RxCUI.',
        'تصفح دواعي الاستعمال والجرعات والتحذيرات والتفاعلات وعلم الأدوية السريري.'
      ),
      to: '/medicines',
    },
    {
      icon: FileUp,
      title: t('PDF Leaflet Analysis & Page Q&A', 'Analyse PDF & Questions par Page', 'تحليل ملفات PDF بأرقام الصفحات'),
      desc: t(
        'Upload external pharmaceutical PDFs, generate summaries, and query them with exact PDF Page N citations.',
        'Importez vos notices PDF, résumez-les et interrogez-les avec indication exacte des numéros de page (Page N).',
        'ارفع نشرات PDF الدوائية واطرح أسئلة عليها مع تحديد أرقام الصفحات بدقة.'
      ),
      to: '/documents',
    },
    {
      icon: Settings,
      title: t('Ollama Runtime & RAG Evaluation', 'Configuration Ollama & Évaluation RAG', 'إعدادات Ollama وتقييم RAG'),
      desc: t(
        'Inspect Llama 3 / pgvector status, trigger live OpenFDA ingestion, and measure Recall@K, MRR, Faithfulness & Relevance.',
        'Supervisez Ollama Llama 3 / pgvector, lancez l’ingestion OpenFDA et mesurez Recall@K, MRR, Faithfulness & Pertinence.',
        'متابعة حالة Ollama Llama 3 وقياس مؤشرات Recall@K وMRR والموثوقية.'
      ),
      to: '/settings',
    },
  ];

  return (
    <div className="space-y-6">
      {/* Precision Hero Section */}
      <section className="rounded-lg bg-white dark:bg-[#121215] border border-zinc-200 dark:border-zinc-800 p-6 sm:p-10">
        <div className="max-w-3xl space-y-5">
          <div className="inline-flex flex-wrap items-center gap-2 px-2.5 py-1 rounded-md bg-[#FAFAFA] dark:bg-[#09090B] border border-zinc-200 dark:border-zinc-800 font-mono text-[11px] text-zinc-600 dark:text-zinc-300">
            <span className="w-2 h-2 rounded-full bg-teal-500" />
            <span className="font-semibold text-teal-700 dark:text-teal-400">
              {medicineCount !== null
                ? `${medicineCount} OpenFDA Labels Indexed`
                : '200+ OpenFDA Labels'}
            </span>
            <span>·</span>
            <span>PostgreSQL + pgvector</span>
            <span>·</span>
            <span>Ollama Llama 3</span>
          </div>

          <h1 className="text-2xl sm:text-4xl font-bold text-zinc-950 dark:text-white tracking-tight leading-tight">
            {t(
              'MediRAG — AI Pharmaceutical Assistant & Verifiable RAG Platform',
              'MediRAG — Assistant Pharmaceutique IA & Plateforme RAG Vérifiable',
              'MediRAG — المساعد الدوائي الذكي ومنصة الاسترجاع المعزز (RAG)'
            )}
          </h1>

          <p className="text-sm sm:text-base text-zinc-600 dark:text-zinc-400 leading-relaxed">
            {t(
              'Grounded strictly in official U.S. OpenFDA drug monographs and user-uploaded pharmaceutical PDF leaflets. MediRAG combines hybrid vector + lexical retrieval, Cross-Encoder reranking, automatic FR/EN/AR language detection, and clinical safety guardrails.',
              'Ancré exclusivement dans les monographies officielles américaines OpenFDA et vos notices PDF importées. MediRAG combine recherche hybride (vecteurs BGE-M3 + BM25), reranking Cross-Encoder, détection automatique FR/EN/AR et garde-fous médicaux stricts.',
              'منصة ذكاء اصطناعي دوائية تعتمد حصرياً على نشرات OpenFDA الأمريكية الرسمية وملفات PDF المرفوعة، مع بحث هجين ودعم تلقائي للعربية والفرنسية والإنجليزية.'
            )}
          </p>

          <div className="flex flex-wrap items-center gap-3 pt-1">
            <Link
              to="/dashboard"
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-md bg-zinc-900 hover:bg-zinc-800 dark:bg-teal-600 dark:hover:bg-teal-500 text-white text-xs sm:text-sm font-semibold transition-colors"
            >
              <LayoutDashboard className="w-4 h-4" />
              <span>
                {t('Open MediRAG Dashboard', 'Ouvrir le Tableau de Bord', 'فتح لوحة التحكم')}
              </span>
              <ArrowRight className="w-4 h-4 rtl:rotate-180" />
            </Link>

            <Link
              to="/chat"
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-md bg-teal-600 hover:bg-teal-700 dark:bg-zinc-800 dark:hover:bg-zinc-700 text-white text-xs sm:text-sm font-semibold transition-colors"
            >
              <MessageSquare className="w-4 h-4" />
              <span>
                {t('Start Pharmaceutical Chat', 'Lancer le Chat Pharmaceutique', 'ابدأ المحادثة الدوائية')}
              </span>
            </Link>

            <Link
              to="/medicines"
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-md border border-zinc-200 dark:border-zinc-800 hover:border-teal-600 text-zinc-700 dark:text-zinc-200 text-xs sm:text-sm font-semibold transition-colors"
            >
              <Pill className="w-4 h-4 text-teal-600 dark:text-teal-400" />
              <span>
                {t('Browse OpenFDA Medicines', 'Explorer les Médicaments', 'تصفح الأدوية')}
              </span>
            </Link>
          </div>
        </div>
      </section>

      {/* 6-Step RAG Architecture Pipeline */}
      <section className="rounded-lg bg-white dark:bg-[#121215] border border-zinc-200 dark:border-zinc-800 p-6 space-y-4">
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <div>
            <span className="font-mono text-[10px] font-semibold uppercase tracking-widest text-teal-600 dark:text-teal-400">
              {t('SYSTEM ARCHITECTURE', 'ARCHITECTURE DU SYSTÈME RAG', 'معمارية نظام RAG')}
            </span>
            <h2 className="text-base sm:text-lg font-bold text-zinc-900 dark:text-zinc-100 mt-0.5">
              {t(
                'End-to-End Retrieval-Augmented Generation Flow',
                'Flux RAG de Bout en Bout : OpenFDA → pgvector → Ollama Llama 3',
                'مسار الاسترجاع والتوليد من OpenFDA إلى Ollama Llama 3'
              )}
            </h2>
          </div>
          <span className="font-mono text-[11px] text-zinc-400" dir="ltr">
            OpenFDA + PDF → Chunker → BGE-M3 → pgvector → Hybrid + Rerank → Llama 3
          </span>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3.5">
          {ragFlow.map((item) => {
            const Icon = item.icon;
            return (
              <div
                key={item.step}
                className="rounded-md bg-[#FAFAFA] dark:bg-[#09090B] border border-zinc-200 dark:border-zinc-800 p-4 space-y-2"
              >
                <div className="flex items-center justify-between">
                  <span className="inline-flex items-center gap-2 font-semibold text-xs text-zinc-900 dark:text-zinc-100">
                    <Icon className="w-4 h-4 text-teal-600 dark:text-teal-400" />
                    {item.title}
                  </span>
                  <span className="font-mono text-[11px] text-zinc-400">{item.step}</span>
                </div>
                <p className="text-xs text-zinc-600 dark:text-zinc-400 leading-relaxed">
                  {item.desc}
                </p>
              </div>
            );
          })}
        </div>
      </section>

      {/* Core Workspace Modules */}
      <section className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {capabilities.map((cap, idx) => {
          const Icon = cap.icon;
          return (
            <Link
              key={idx}
              to={cap.to}
              className="group rounded-lg bg-white dark:bg-[#121215] border border-zinc-200 dark:border-zinc-800 hover:border-teal-600 dark:hover:border-teal-500 p-5 flex flex-col justify-between gap-4 transition-colors"
            >
              <div className="space-y-2">
                <div className="w-8 h-8 rounded-md bg-teal-50 dark:bg-teal-950/60 border border-teal-200 dark:border-teal-800 text-teal-700 dark:text-teal-300 flex items-center justify-center">
                  <Icon className="w-4 h-4" />
                </div>
                <h3 className="font-bold text-sm text-zinc-900 dark:text-zinc-100 group-hover:text-teal-600 dark:group-hover:text-teal-400 transition-colors">
                  {cap.title}
                </h3>
                <p className="text-xs text-zinc-600 dark:text-zinc-400 leading-relaxed">
                  {cap.desc}
                </p>
              </div>
              <span className="inline-flex items-center gap-1 text-xs font-semibold text-teal-700 dark:text-teal-400">
                <span>{t('Open', 'Accéder', 'فتح')}</span>
                <ArrowRight className="w-3.5 h-3.5 rtl:rotate-180" />
              </span>
            </Link>
          );
        })}
      </section>
    </div>
  );
};
