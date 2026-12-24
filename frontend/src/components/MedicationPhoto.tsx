import React, { useEffect, useState } from 'react';
import type { Medication } from '../types';

interface MedicationPhotoProps {
  medication: Pick<Medication, 'brand_name' | 'image_url'>;
  className?: string;
}

export const MedicationPhoto: React.FC<MedicationPhotoProps> = ({
  medication,
  className = 'w-20 h-20 rounded object-cover shrink-0 border border-neutral-100',
}) => {
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    setFailed(false);
  }, [medication.image_url]);

  if (!medication.image_url || !medication.image_url.trim() || failed) {
    return null;
  }

  return (
    <img
      src={medication.image_url.trim()}
      alt={medication.brand_name}
      onError={() => setFailed(true)}
      className={className}
    />
  );
};
