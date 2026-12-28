import { Link } from 'react-router-dom';
import { ArrowRight, CalendarDays, Ticket as TicketIcon } from 'lucide-react';
import { useAuthStore } from '../../store/authStore.js';
import { useClinicStore } from '../../store/clinicStore.js';
import { useMyTickets } from '../../hooks/useMyTickets.js';
import { useI18n } from '../../hooks/useI18n.js';
import { formatDate, formatTime } from '../../utils/format.js';
import { PageHeader } from '../../components/common/PageHeader.jsx';
import { Button } from '../../components/common/Button.jsx';
import { EmptyState } from '../../components/common/EmptyState.jsx';
import { Card, CardBody, CardHeader } from '../../components/common/Card.jsx';
import { StatusBadge } from '../../components/common/Badge.jsx';
import { TicketCard } from '../../components/tickets/TicketCard.jsx';
import { EstimateNote } from '../../components/dashboard/EstimateNote.jsx';

export function PatientDashboardPage() {
  const { t, language } = useI18n();
  const user = useAuthStore((state) => state.user);
  const clinic = useClinicStore((state) => state.clinic);
  const days = useClinicStore((state) => state.days);
  const activeDayId = useClinicStore((state) => state.activeDayId);
  const { active, latest, history } = useMyTickets();
  const activeDay = days.find((day) => day.id === activeDayId);

  return (
    <div className="space-y-6">
      <PageHeader
        title={t('patient.welcome', { name: user?.fullName?.split(' ')[0] ?? '' })}
        subtitle={t('patient.welcomeSubtitle')}
        actions={
          <Button icon={TicketIcon} as={Link} to="/patient/tickets/new">
            {t('common.newTicket')}
          </Button>
        }
      />

      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_300px]">
        <div className="space-y-4">
          {latest ? (
            <>
              <div className="flex items-center justify-between gap-3">
                <h2 className="text-sm font-semibold text-navy-900">
                  {t('patient.currentTicket')}
                </h2>
                <Link
                  to="/patient/ticket"
                  className="inline-flex items-center gap-1 text-xs font-medium text-teal-700 hover:underline"
                >
                  {t('patient.liveTracking')}
                  <ArrowRight className="h-3.5 w-3.5 rtl:rotate-180" />
                </Link>
              </div>
              <TicketCard ticket={latest} day={activeDay} clinicName={clinic?.name} />
              <EstimateNote />
            </>
          ) : (
            <Card>
              <EmptyState
                icon={TicketIcon}
                title={t('patient.noTicketTitle')}
                description={t('patient.noTicketBody')}
                action={
                  <Button icon={TicketIcon} as={Link} to="/patient/tickets/new">
                    {t('common.newTicket')}
                  </Button>
                }
              />
            </Card>
          )}
        </div>

        <div className="space-y-4">
          <Card>
            <CardHeader title={t('common.consultationDay')} />
            <CardBody className="space-y-3">
              <div className="flex items-start gap-2.5">
                <CalendarDays className="mt-0.5 h-4 w-4 text-teal-700" />
                <div>
                  <p className="data-value">
                    {activeDay
                      ? formatDate(activeDay.date, language)
                      : t('patient.noActiveDay')}
                  </p>
                  {activeDay?.openedAt ? (
                    <p className="mt-0.5 text-xs text-ink-muted">
                      {t('common.time')} : {formatTime(activeDay.openedAt, language)}
                    </p>
                  ) : null}
                </div>
              </div>
              <div className="border-t border-line pt-3">
                <p className="data-label">{t('common.patientsAhead')}</p>
                <p className="mt-1 text-2xl font-semibold text-navy-900">
                  {active?.patientsAhead ?? '—'}
                </p>
              </div>
            </CardBody>
          </Card>

          <Card>
            <CardHeader title={t('patient.ticketHistory')} />
            <CardBody className="p-0">
              {history.length ? (
                <ul className="divide-y divide-line">
                  {history.slice(0, 5).map((ticket) => (
                    <li
                      key={ticket.id}
                      className="flex items-center justify-between gap-2 px-5 py-3"
                    >
                      <div>
                        <p className="font-mono text-xs font-semibold text-navy-900">
                          {ticket.number}
                        </p>
                        <p className="text-[11px] text-ink-subtle">
                          {t(`reasons.${ticket.reasonKey.toLowerCase()}`)} ·{' '}
                          {formatTime(ticket.createdAt, language)}
                        </p>
                      </div>
                      <StatusBadge status={ticket.status} />
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="px-5 py-6 text-center text-xs text-ink-subtle">
                  {t('patient.noHistory')}
                </p>
              )}
            </CardBody>
          </Card>
        </div>
      </div>
    </div>
  );
}
