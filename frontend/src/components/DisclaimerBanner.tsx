import React from 'react';
import { ShieldAlert } from 'lucide-react';
import { useApp } from '../context/AppContext';

export const DisclaimerBanner: React.FC = () => {
  const { t } = useApp();

  return (
    <div className="rounded-xl border border-sky-200/80 dark:border-sky-900/70 bg-gradient-to-r from-sky-50 via-white to-teal-50 dark:from-slate-900 dark:via-slate-900 dark:to-teal-950/30 px-4 py-2.5 flex items-start gap-3 shadow-sm">
      <ShieldAlert className="w-5 h-5 text-sky-600 dark:text-teal-400 shrink-0 mt-0.5" />
      <p className="text-xs text-slate-600 dark:text-slate-300 leading-relaxed">
        <strong className="text-slate-900 dark:text-white">
          {t('Medical Safety Disclaimer:', 'Avertissement Médical :', 'إخلاء مسؤولية طبي:')}
        </strong>{' '}
        {t(
          'PharmaRAG AI answers strictly from verified pharmaceutical leaflets (ANSM, EMA, FDA, WHO, Moroccan MoH). It never prescribes, diagnoses, or recommends starting, stopping, or modifying treatment. Always consult a physician or pharmacist. In an emergency, call 15 / 112 / 911 immediately.',
          'PharmaRAG AI répond exclusivement à partir de documents pharmaceutiques vérifiés (ANSM, EMA, FDA, OMS, Ministère de la Santé du Maroc). Il ne remplace jamais un médecin ou un pharmacien et ne recommande jamais de modifier un traitement. En cas d’urgence, appelez le 15 ou le 112.',
          'يعتمد نظام PharmaRAG AI حصرياً على النشرات الدوائية الرسمية المعتمدة (ANSM، EMA، FDA، WHO، وزارة الصحة المغربية). لا يُغني أبداً عن استشارة الطبيب أو الصيدلي ولا يوصي ببدء أو إيقاف أي علاج. في حالات الطوارئ اتصل بالإسعاف (15 / 112 / 911) فوراً.'
        )}
      </p>
    </div>
  );
};
