import { formatDate, formatDuration, formatTime } from '../../utils/format.js';
import { useI18n } from '../../hooks/useI18n.js';
import { Dialog } from '../common/Dialog.jsx';
import { PriorityBadge, ReasonBadge, StatusBadge } from '../common/Badge.jsx';
import { StatusTimeline } from '../queue/StatusTimeline.jsx';
import { TicketQr } from './TicketQr.jsx';

export function TicketDetailsDialog({ ticket, days, onClose }) {
  const { t, language } = useI18n();
  const day = days?.find((candidate) => candidate.id === ticket?.dayId);

  return (
    <Dialog
      open={Boolean(ticket)}
      onClose={onClose}
      title={ticket ? `${t('secretary.ticketDetails')} · ${ticket.number}` : ''}
      subtitle={ticket?.patientName}
      size="lg"
    >
      {ticket ? (
        <div className="grid gap-6 sm:grid-cols-2">
          <div className="space-y-4">
            <div className="flex flex-wrap gap-2">
              <StatusBadge status={ticket.status} />
              <ReasonBadge reasonKey={ticket.reasonKey} />
              <PriorityBadge isEmergency={ticket.isEmergency} />
            </div>
            <dl className="divide-y divide-line rounded-md border border-line">
              {[
                [t('common.patient'), ticket.patientName],
                [t('common.doctor'), ticket.doctorName],
                [t('common.specialty'), ticket.specialtyNameFr],
                [t('common.room'), ticket.room],
                [t('common.registeredAt'), formatTime(ticket.createdAt, language)],
                [
                  t('common.estimatedTime'),
                  ticket.estimatedAt
                    ? `${formatTime(ticket.estimatedAt, language)} (~${formatDuration(ticket.estimatedWaitMinutes)})`
                    : '—',
                ],
                [t('common.patientsAhead'), ticket.patientsAhead ?? '—'],
                [t('common.consultationDay'), day ? formatDate(day.date, language) : '—'],
                ...(ticket.delayMinutes > 0
                  ? [[t('common.addDelay'), `+${ticket.delayMinutes} ${t('common.min')}`]]
                  : []),
              ].map(([label, value]) => (
                <div
                  key={label}
                  className="flex items-center justify-between gap-4 px-3 py-2.5 text-xs"
                >
                  <dt className="text-ink-muted">{label}</dt>
                  <dd className="text-end font-medium text-navy-900">{value}</dd>
                </div>
              ))}
            </dl>
          </div>

          <div className="space-y-5">
            <div>
              <p className="section-label mb-2">{t('common.status')}</p>
              <StatusTimeline status={ticket.status} />
            </div>
            <div className="flex justify-center border-t border-line pt-4">
              <TicketQr ticketId={ticket.id} size={112} />
            </div>
          </div>
        </div>
      ) : null}
    </Dialog>
  );
}
