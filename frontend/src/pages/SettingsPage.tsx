import React from 'react';
import { Link } from 'react-router-dom';

export const SettingsPage: React.FC = () => {
  return (
    <div className="max-w-3xl mx-auto px-5 py-8 space-y-6">
      <div className="space-y-1.5">
        <h1 className="text-2xl font-semibold text-neutral-900 tracking-tight">
          À propos de MediGuide
        </h1>
        <p className="text-sm text-neutral-600 leading-relaxed">
          MediGuide permet de consulter des notices simplifiées de médicaments en français, de
          comparer deux traitements et d’analyser vos propres notices au format PDF.
        </p>
      </div>

      <div className="bg-white border border-neutral-200 rounded-md p-6 space-y-3 text-sm text-neutral-700 leading-relaxed">
        <h2 className="font-semibold text-neutral-900">Précautions d’utilisation</h2>
        <p>
          Les informations présentées sont issues des notices officielles des médicaments à titre
          purement informatif et pédagogique. Elles ne constituent jamais une prescription médicale
          ni un diagnostic.
        </p>
        <p>
          En cas de doute sur un médicament, une posologie ou une interaction, demandez toujours
          conseil à votre pharmacien ou à votre médecin.
        </p>
        <div className="pt-2">
          <Link
            to="/"
            className="inline-block px-4 py-2 rounded bg-neutral-900 text-white text-xs font-medium"
          >
            Retour à la recherche de médicaments
          </Link>
        </div>
      </div>
    </div>
  );
};
