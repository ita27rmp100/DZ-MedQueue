import { Check, Clock3, Zap } from 'lucide-react';
import { REASON_LIST } from '../../utils/constants.js';
import { formatDuration } from '../../utils/format.js';
import { useI18n } from '../../hooks/useI18n.js';

export function ConsultationReasonPicker({ value, onChange, includeEmergency = false }) {
  const { t } = useI18n();
  const reasons = REASON_LIST.filter((reason) => includeEmergency || reason.key !== 'URGENCE');

  return (
    <div
      className={`grid gap-2.5 ${reasons.length === 2 ? 'sm:grid-cols-2' : 'sm:grid-cols-3'}`}
      role="radiogroup"
    >
      {reasons.map((reason) => {
        const selected = value === reason.key;
        return (
          <button
            key={reason.key}
            type="button"
            role="radio"
            aria-checked={selected}
            onClick={() => onChange(reason.key)}
            className={`relative flex flex-col rounded-md border p-4 text-start transition-colors ${
              selected
                ? 'border-teal-600 bg-teal-50/60 ring-1 ring-teal-600'
                : 'border-line bg-white hover:border-navy-600/40'
            }`}
          >
            <div className="flex items-center justify-between gap-2">
              {reason.priority ? (
                <Zap className="h-4 w-4 text-clinical-red" />
              ) : (
                <Clock3 className="h-4 w-4 text-teal-600" />
              )}
              {selected ? (
                <span className="flex h-5 w-5 items-center justify-center rounded-full bg-teal-600 text-white">
                  <Check className="h-3 w-3" />
                </span>
              ) : null}
            </div>
            <p className="mt-3 text-sm font-semibold text-navy-900">{t(reason.labelKey)}</p>
            <p className="mt-1 text-xs text-ink-muted">
              {reason.priority
                ? t('reasons.urgenceShort')
                : formatDuration(reason.durationMinutes)}
            </p>
          </button>
        );
      })}
    </div>
  );
}
