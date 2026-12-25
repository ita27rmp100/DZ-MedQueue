import { Link } from 'react-router-dom';
import {
  BellRing,
  CalendarDays,
  CheckCircle2,
  Clock3,
  ListOrdered,
  Stethoscope,
  UserX,
  Users,
} from 'lucide-react';
import { TICKET_STATUS } from '../../utils/constants.js';
import { formatDate, formatTime } from '../../utils/format.js';
import { getOrderedWaitingQueue } from '../../utils/queueEstimation.js';
import { useClinicStore } from '../../store/clinicStore.js';
import { useI18n } from '../../hooks/useI18n.js';
import { PageHeader } from '../../components/common/PageHeader.jsx';
import { Card, CardBody, CardHeader } from '../../components/common/Card.jsx';
import { Button } from '../../components/common/Button.jsx';
import { EmptyState } from '../../components/common/EmptyState.jsx';
import { DayStatusBadge, ReasonBadge } from '../../components/common/Badge.jsx';
import { MetricStrip } from '../../components/dashboard/MetricStrip.jsx';
import { QueueDistribution } from '../../components/dashboard/QueueDistribution.jsx';
import { EstimateNote } from '../../components/dashboard/EstimateNote.jsx';

export function SecretaryDashboardPage() {
  const { t, language } = useI18n();
  const days = useClinicStore((state) => state.days);
  const tickets = useClinicStore((state) => state.tickets);
  const activeDayId = useClinicStore((state) => state.activeDayId);
  const stats = useClinicStore((state) => state.stats);

  const activeDay = days.find((day) => day.id === activeDayId);
  const waiting = getOrderedWaitingQueue(
    tickets.filter((ticket) => ticket.dayId === activeDayId),
  );
  const inConsultation = tickets.find(
    (ticket) => ticket.dayId === activeDayId && ticket.status === TICKET_STATUS.EN_CONSULTATION,
  );

  const metrics = [
    { label: t('secretary.totalPatients'), value: stats.total, Icon: Users },
    {
      label: t('secretary.waiting'),
      value: stats.waiting,
      Icon: Clock3,
      iconClassName: 'text-clinical-slate',
    },
    {
      label: t('secretary.called'),
      value: stats.called,
      Icon: BellRing,
      iconClassName: 'text-clinical-amber',
    },
    {
      label: t('secretary.inConsultation'),
      value: stats.inConsultation,
      Icon: Stethoscope,
      iconClassName: 'text-teal-700',
    },
    {
      label: t('secretary.completed'),
      value: stats.completed,
      Icon: CheckCircle2,
      iconClassName: 'text-clinical-green',
    },
    {
      label: t('secretary.absent'),
      value: stats.absent,
      Icon: UserX,
      iconClassName: 'text-clinical-red',
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title={t('secretary.dashboardTitle')}
        subtitle={t('secretary.dashboardSubtitle')}
        actions={
          <Button as={Link} to="/secretary/queue" icon={ListOrdered}>
            {t('nav.queue')}
          </Button>
        }
      />

      <MetricStrip items={metrics} columns="grid-cols-2 md:grid-cols-3 xl:grid-cols-6" />

      <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_340px]">
        <Card>
          <CardHeader
            title={t('secretary.queueOverview')}
            subtitle={
              activeDay
                ? t('patient.dayInfo', {
                    date: formatDate(activeDay.date, language),
                  })
                : t('patient.noActiveDay')
            }
            actions={
              <Button as={Link} to="/secretary/queue" variant="ghost" size="sm">
                {t('common.viewQueue')}
              </Button>
            }
          />
          <CardBody>
            {waiting.length ? (
              <ul className="divide-y divide-line">
                {waiting.slice(0, 6).map((ticket) => (
                  <li
                    key={ticket.id}
                    className="flex flex-wrap items-center justify-between gap-3 py-3 first:pt-0 last:pb-0"
                  >
                    <div className="flex items-center gap-3">
                      <span className="flex h-7 w-7 items-center justify-center rounded-md bg-canvas text-[11px] font-semibold text-navy-800">
                        {ticket.patientsAhead + 1}
                      </span>
                      <div>
                        <p className="text-sm font-medium text-navy-900">
                          {ticket.patientName}
                        </p>
                        <p className="font-mono text-[11px] text-ink-subtle">{ticket.number}</p>
                      </div>
                    </div>
                    <div className="flex items-center gap-3">
                      <ReasonBadge reasonKey={ticket.reasonKey} />
                      <div className="text-end">
                        <p className="text-xs font-semibold text-navy-900">
                          {formatTime(ticket.estimatedAt, language)}
                        </p>
                        <p className="text-[11px] text-ink-subtle">
                          ~{ticket.estimatedWaitMinutes} {t('common.min')}
                        </p>
                      </div>
                    </div>
                  </li>
                ))}
              </ul>
            ) : (
              <EmptyState compact icon={ListOrdered} title={t('common.emptyQueue')} />
            )}
            <EstimateNote className="mt-4 border-t border-line pt-3" />
          </CardBody>
        </Card>

        <div className="space-y-5">
          <Card>
            <CardHeader title={t('common.consultationDay')} />
            <CardBody className="space-y-4">
              {activeDay ? (
                <>
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2.5">
                      <CalendarDays className="h-4 w-4 text-teal-700" />
                      <p className="text-sm font-semibold text-navy-900">
                        {formatDate(activeDay.date, language)}
                      </p>
                    </div>
                    <DayStatusBadge status={activeDay.status} />
                  </div>
                  {activeDay.openedAt ? (
                    <p className="data-label">
                      {t('common.time')} : {formatTime(activeDay.openedAt, language)}
                    </p>
                  ) : null}
                </>
              ) : (
                <p className="text-xs text-ink-muted">{t('patient.noActiveDay')}</p>
              )}
              <div className="border-t border-line pt-4">
                <p className="section-label mb-3">{t('secretary.dayStats')}</p>
                <QueueDistribution stats={stats} />
              </div>
              <Button
                as={Link}
                to="/secretary/days"
                variant="secondary"
                size="sm"
                className="w-full"
              >
                {t('nav.days')}
              </Button>
            </CardBody>
          </Card>

          {inConsultation ? (
            <Card>
              <CardHeader title={t('status.EN_CONSULTATION')} />
              <CardBody>
                <p className="text-sm font-semibold text-navy-900">
                  {inConsultation.patientName}
                </p>
                <p className="mt-0.5 text-xs text-ink-muted">
                  {inConsultation.number} · {inConsultation.doctorName} · {inConsultation.room}
                </p>
              </CardBody>
            </Card>
          ) : null}
        </div>
      </div>
    </div>
  );
}
