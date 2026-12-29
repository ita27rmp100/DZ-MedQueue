import { useI18n } from '../../hooks/useI18n.js';
import { formatTime } from '../../utils/format.js';
import { PriorityBadge, ReasonBadge, StatusBadge } from '../common/Badge.jsx';
import { EmptyState } from '../common/EmptyState.jsx';
import { TableSkeleton } from '../common/LoadingState.jsx';
import { TicketActions } from './TicketActions.jsx';

function PatientAvatar({ name }) {
  const initials = name
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? '')
    .join('');
  return (
    <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-navy-900/5 text-[11px] font-semibold text-navy-800">
      {initials}
    </span>
  );
}

export function QueueTable({
  tickets,
  loading = false,
  role,
  onAction,
  onViewDetails,
  emptyTitle,
  emptyDescription,
}) {
  const { t, language } = useI18n();

  if (loading) return <TableSkeleton rows={6} />;

  if (!tickets.length) {
    return (
      <EmptyState title={emptyTitle ?? t('common.emptyQueue')} description={emptyDescription} />
    );
  }

  return (
    <>
      {/* Desktop / tablet: structured table */}
      <div className="hidden overflow-x-auto md:block">
        <table className="w-full border-collapse text-start">
          <thead>
            <tr className="border-b border-line bg-canvas/60 text-start text-[11px] font-semibold uppercase tracking-[0.06em] text-ink-subtle">
              <th className="px-4 py-3 text-start">{t('common.ticketNumber')}</th>
              <th className="px-4 py-3 text-start">{t('common.patient')}</th>
              <th className="px-4 py-3 text-start">{t('common.reason')}</th>
              <th className="px-4 py-3 text-start">{t('common.registeredAt')}</th>
              <th className="px-4 py-3 text-start">{t('common.estimatedTime')}</th>
              <th className="px-4 py-3 text-start">{t('common.status')}</th>
              <th className="px-4 py-3 text-end">{t('common.actions')}</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            {tickets.map((ticket) => (
              <tr
                key={ticket.id}
                className={`transition-colors hover:bg-canvas/60 ${
                  ticket.isEmergency ? 'bg-clinical-redBg/30' : ''
                }`}
              >
                <td className="px-4 py-3 align-middle">
                  <div className="flex flex-col gap-1">
                    <span className="font-mono text-sm font-semibold text-navy-900">
                      {ticket.number}
                    </span>
                    <PriorityBadge isEmergency={ticket.isEmergency} />
                  </div>
                </td>
                <td className="px-4 py-3 align-middle">
                  <div className="flex items-center gap-2.5">
                    <PatientAvatar name={ticket.patientName} />
                    <div className="min-w-0">
                      <p className="truncate font-medium text-navy-900">{ticket.patientName}</p>
                      <p className="text-[11px] text-ink-subtle">
                        {ticket.doctorName} · {ticket.room}
                      </p>
                    </div>
                  </div>
                </td>
                <td className="px-4 py-3 align-middle">
                  <ReasonBadge reasonKey={ticket.reasonKey} />
                  {ticket.delayMinutes > 0 ? (
                    <p className="mt-1 text-[11px] text-clinical-amber">
                      +{ticket.delayMinutes} {t('common.min')}
                    </p>
                  ) : null}
                </td>
                <td className="px-4 py-3 align-middle text-xs text-ink-muted">
                  {formatTime(ticket.createdAt, language)}
                </td>
                <td className="px-4 py-3 align-middle">
                  {ticket.estimatedAt ? (
                    <div>
                      <p className="text-sm font-semibold text-navy-900">
                        {ticket.estimatedWaitMinutes === 0
                          ? t('common.now')
                          : formatTime(ticket.estimatedAt, language)}
                      </p>
                      <p className="text-[11px] text-ink-subtle">
                        {ticket.estimatedWaitMinutes === 0
                          ? ''
                          : `~${ticket.estimatedWaitMinutes} ${t('common.min')}`}
                      </p>
                    </div>
                  ) : (
                    <span className="text-xs text-ink-subtle">—</span>
                  )}
                </td>
                <td className="px-4 py-3 align-middle">
                  <StatusBadge status={ticket.status} />
                </td>
                <td className="px-4 py-3 align-middle">
                  <TicketActions
                    ticket={ticket}
                    role={role}
                    onAction={onAction}
                    onViewDetails={onViewDetails}
                    compact
                  />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Mobile: stacked rows, no horizontal scroll */}
      <div className="divide-y divide-line md:hidden">
        {tickets.map((ticket) => (
          <div
            key={ticket.id}
            className={`space-y-3 px-4 py-4 ${
              ticket.isEmergency ? 'bg-clinical-redBg/30' : ''
            }`}
          >
            <div className="flex items-start justify-between gap-3">
              <div>
                <div className="flex items-center gap-2">
                  <span className="font-mono text-sm font-semibold text-navy-900">
                    {ticket.number}
                  </span>
                  <PriorityBadge isEmergency={ticket.isEmergency} />
                </div>
                <p className="mt-1 text-sm font-medium text-navy-900">{ticket.patientName}</p>
                <p className="text-[11px] text-ink-subtle">
                  {ticket.doctorName} · {ticket.room}
                </p>
              </div>
              <StatusBadge status={ticket.status} />
            </div>
            <div className="grid grid-cols-2 gap-2 text-xs">
              <div>
                <span className="data-label">{t('common.reason')}</span>
                <div className="mt-1">
                  <ReasonBadge reasonKey={ticket.reasonKey} />
                </div>
              </div>
              <div>
                <span className="data-label">{t('common.estimatedTime')}</span>
                <p className="mt-1 font-medium text-navy-900">
                  {ticket.estimatedAt
                    ? ticket.estimatedWaitMinutes === 0
                      ? t('common.now')
                      : formatTime(ticket.estimatedAt, language)
                    : '—'}
                </p>
              </div>
            </div>
            <TicketActions
              ticket={ticket}
              role={role}
              onAction={onAction}
              onViewDetails={onViewDetails}
            />
          </div>
        ))}
      </div>
    </>
  );
}
