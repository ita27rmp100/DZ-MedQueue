import { CalendarDays, Clock3, MapPin, Stethoscope, Users } from 'lucide-react';
import { formatDate, formatTime, formatDuration } from '../../utils/format.js';
import { useI18n } from '../../hooks/useI18n.js';
import { StatusBadge, PriorityBadge } from '../common/Badge.jsx';
import { TicketQr } from './TicketQr.jsx';

function InfoLine({ Icon, label, value }) {
  return (
    <div className="flex items-start gap-2.5">
      <Icon className="mt-0.5 h-4 w-4 shrink-0 text-ink-subtle" />
      <div>
        <p className="data-label">{label}</p>
        <p className="data-value">{value}</p>
      </div>
    </div>
  );
}

export function TicketCard({ ticket, day, clinicName }) {
  const { t, language, dir } = useI18n();

  return (
    <div className="surface overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-3 bg-navy-900 px-5 py-4 text-white">
        <div>
          <p className="text-[11px] uppercase tracking-[0.08em] text-teal-200">{clinicName}</p>
          <p className="mt-1 font-mono text-2xl font-semibold tracking-tight">
            {ticket.number}
          </p>
        </div>
        <div className="flex flex-col items-start gap-1.5 sm:items-end">
          <StatusBadge status={ticket.status} />
          <PriorityBadge isEmergency={ticket.isEmergency} />
        </div>
      </div>

      <div className="grid gap-6 p-5 sm:grid-cols-[1fr_auto] sm:items-start">
        <div className="space-y-4">
          <div className="grid grid-cols-2 gap-3 rounded-md border border-line bg-canvas/60 p-3.5">
            <div>
              <p className="data-label">{t('common.patientsAhead')}</p>
              <p className="mt-1 flex items-baseline gap-1 text-2xl font-semibold text-navy-900">
                <Users className="h-4 w-4 text-teal-600" />
                {ticket.patientsAhead ?? '—'}
              </p>
            </div>
            <div>
              <p className="data-label">{t('patient.estimatedPassage')}</p>
              <p className="mt-1 flex items-baseline gap-1 text-2xl font-semibold text-navy-900">
                <Clock3 className="h-4 w-4 text-teal-600" />
                {ticket.estimatedWaitMinutes === 0
                  ? t('common.now')
                  : ticket.estimatedAt
                    ? formatTime(ticket.estimatedAt, language)
                    : '—'}
              </p>
              {ticket.estimatedWaitMinutes > 0 ? (
                <p className="mt-0.5 text-[11px] text-ink-subtle">
                  ~{formatDuration(ticket.estimatedWaitMinutes)}
                </p>
              ) : null}
            </div>
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            <InfoLine
              Icon={Stethoscope}
              label={t('common.doctor')}
              value={`${ticket.doctorName} · ${ticket.specialtyNameFr}`}
            />
            <InfoLine Icon={MapPin} label={t('common.room')} value={ticket.room || '—'} />
            <InfoLine
              Icon={CalendarDays}
              label={t('common.consultationDay')}
              value={day ? formatDate(day.date, language) : t('patient.noActiveDay')}
            />
            <InfoLine
              Icon={Clock3}
              label={t('common.reason')}
              value={`${t(`reasons.${ticket.reasonKey.toLowerCase()}`)} · ${formatDuration(ticket.estimatedDurationMinutes)}`}
            />
          </div>
        </div>

        <div className="flex flex-col items-center border-t border-line pt-4 sm:border-s sm:border-t-0 sm:ps-6 sm:pt-0">
          <TicketQr ticketId={ticket.id} />
          <p
            dir={dir === 'rtl' ? 'rtl' : 'ltr'}
            className="mt-2 font-mono text-[11px] text-ink-subtle"
          >
            {ticket.id}
          </p>
        </div>
      </div>
    </div>
  );
}
