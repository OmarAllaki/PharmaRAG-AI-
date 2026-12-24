import React from 'react';
import { ShieldAlert } from 'lucide-react';
import { useApp } from '../context/AppContext';

export const DisclaimerBanner: React.FC = () => {
  const { t } = useApp();

  return (
    <div className="rounded-lg bg-white dark:bg-[#121215] border border-zinc-200 dark:border-zinc-800 border-s-2 border-s-teal-600 px-3.5 py-2 flex items-start gap-2.5 text-xs">
      <ShieldAlert className="w-4 h-4 text-teal-600 dark:text-teal-400 shrink-0 mt-0.5" />
      <p className="text-zinc-600 dark:text-zinc-400 leading-relaxed">
        <strong className="font-semibold text-zinc-900 dark:text-zinc-100">
          {t(
            'US OpenFDA Origin & Medical Safety Notice:',
            'Origine Réglementaire OpenFDA US & Sécurité Médicale :',
            'تنبيه المصدر التنظيمي (OpenFDA US) والسلامة الطبية:'
          )}
        </strong>{' '}
        {t(
          'Drug records originate from official U.S. FDA SPL labels (api.fda.gov) and may differ from Moroccan marketing authorizations (AMM / DMP Morocco). MediRAG never prescribes, diagnoses, or claims an undocumented drug combination is safe—always consult a physician or pharmacist.',
          'Les notices proviennent de la FDA américaine (api.fda.gov) et peuvent différer des AMM au Maroc (DMP). MediRAG ne prescrit jamais, ne pose aucun diagnostic et n’affirme jamais qu’une interaction non documentée est sans risque — consultez toujours un médecin ou pharmacien.',
          'تستند بيانات الأدوية إلى نشرات هيئة الغذاء والدواء الأمريكية (US FDA) وقد تختلف عن التراخيص المعتمدة في المغرب (DMP). لا يقدم MediRAG وصفات طبية ولا يؤكد أمان أي تفاعل دوائي غير موثق — استشر دائماً الطبيب أو الصيدلي.'
        )}
      </p>
    </div>
  );
};
