import { BellRing, CheckCircle2, Clock3, Stethoscope, UserX, Zap } from 'lucide-react';
import { DAY_STATUS, TICKET_STATUS } from '../../utils/constants.js';
import { useI18n } from '../../hooks/useI18n.js';

const STATUS_STYLES = {
  [TICKET_STATUS.EN_ATTENTE]: {
    className: 'bg-clinical-slateBg text-clinical-slate',
    Icon: Clock3,
  },
  [TICKET_STATUS.APPELE]: {
    className: 'bg-clinical-amberBg text-clinical-amber',
    Icon: BellRing,
  },
  [TICKET_STATUS.EN_CONSULTATION]: {
    className: 'bg-teal-50 text-teal-700',
    Icon: Stethoscope,
  },
  [TICKET_STATUS.TERMINE]: {
    className: 'bg-clinical-greenBg text-clinical-green',
    Icon: CheckCircle2,
  },
  [TICKET_STATUS.ABSENT]: {
    className: 'bg-clinical-redBg text-clinical-red',
    Icon: UserX,
  },
};

const DAY_STYLES = {
  [DAY_STATUS.PLANIFIEE]: 'bg-clinical-slateBg text-clinical-slate',
  [DAY_STATUS.OUVERTE]: 'bg-clinical-greenBg text-clinical-green',
  [DAY_STATUS.FERMEE]: 'bg-clinical-amberBg text-clinical-amber',
};

function BaseBadge({ className = '', Icon, children }) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded px-2 py-0.5 text-xs font-medium whitespace-nowrap ${className}`}
    >
      {Icon ? <Icon className="h-3.5 w-3.5 shrink-0" /> : null}
      {children}
    </span>
  );
}

export function StatusBadge({ status, showIcon = true }) {
  const { t } = useI18n();
  const style = STATUS_STYLES[status] ?? STATUS_STYLES[TICKET_STATUS.EN_ATTENTE];
  return (
    <BaseBadge className={style.className} Icon={showIcon ? style.Icon : null}>
      {t(`status.${status}`)}
    </BaseBadge>
  );
}

export function DayStatusBadge({ status }) {
  const { t } = useI18n();
  return (
    <BaseBadge className={DAY_STYLES[status] ?? DAY_STYLES[DAY_STATUS.PLANIFIEE]}>
      <span className="h-1.5 w-1.5 rounded-full bg-current" />
      {t(`dayStatus.${status}`)}
    </BaseBadge>
  );
}

export function PriorityBadge({ isEmergency }) {
  const { t } = useI18n();
  if (!isEmergency) return null;
  return (
    <BaseBadge className="bg-clinical-redBg text-clinical-red" Icon={Zap}>
      {t('common.urgent')}
    </BaseBadge>
  );
}

export function ReasonBadge({ reasonKey }) {
  const { t } = useI18n();
  const isUrgent = reasonKey === 'URGENCE';
  return (
    <BaseBadge
      className={
        isUrgent
          ? 'bg-clinical-redBg text-clinical-red'
          : 'bg-canvas text-ink-muted border border-line'
      }
    >
      {t(`reasons.${reasonKey.toLowerCase()}`)}
    </BaseBadge>
  );
}
