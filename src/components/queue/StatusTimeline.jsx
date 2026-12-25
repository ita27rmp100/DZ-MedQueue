import { Check, Clock3 } from 'lucide-react';
import { TICKET_STATUS } from '../../utils/constants.js';
import { useI18n } from '../../hooks/useI18n.js';

const FLOW = [
  TICKET_STATUS.EN_ATTENTE,
  TICKET_STATUS.APPELE,
  TICKET_STATUS.EN_CONSULTATION,
  TICKET_STATUS.TERMINE,
];

export function StatusTimeline({ status }) {
  const { t } = useI18n();
  const absent = status === TICKET_STATUS.ABSENT;
  const activeIndex = FLOW.indexOf(status);

  if (absent) {
    return (
      <div className="rounded-md border border-clinical-red/25 bg-clinical-redBg px-3.5 py-3">
        <p className="text-xs font-semibold text-clinical-red">{t('status.ABSENT')}</p>
        <p className="mt-1 text-xs text-ink-muted">{t('patient.absentInstruction')}</p>
      </div>
    );
  }

  return (
    <ol className="space-y-2.5">
      {FLOW.map((step, index) => {
        const done = activeIndex > index || status === TICKET_STATUS.TERMINE;
        const current = activeIndex === index;
        return (
          <li key={step} className="flex items-center gap-3">
            <span
              className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-full border text-[11px] font-semibold ${
                done
                  ? 'border-clinical-green bg-clinical-green text-white'
                  : current
                    ? 'border-teal-600 bg-teal-600 text-white'
                    : 'border-line bg-white text-ink-subtle'
              }`}
            >
              {done ? (
                <Check className="h-3.5 w-3.5" />
              ) : current ? (
                <Clock3 className="h-3 w-3" />
              ) : (
                index + 1
              )}
            </span>
            <span
              className={`text-xs ${
                done || current ? 'font-medium text-navy-900' : 'text-ink-subtle'
              }`}
            >
              {t(`status.${step}`)}
            </span>
          </li>
        );
      })}
    </ol>
  );
}
