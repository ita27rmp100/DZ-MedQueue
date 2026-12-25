import { Info } from 'lucide-react';
import { useI18n } from '../../hooks/useI18n.js';

/** Explicitly labels frontend estimations as illustrative, not authoritative. */
export function EstimateNote({ className = '' }) {
  const { t } = useI18n();
  return (
    <p className={`flex items-start gap-2 text-[11px] leading-5 text-ink-subtle ${className}`}>
      <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" />
      <span>{t('common.estimateDisclaimer')}</span>
    </p>
  );
}
