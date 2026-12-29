import { useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  BellRing,
  CheckCircle2,
  Clock3,
  ListOrdered,
  Play,
  Stethoscope,
  Users,
} from 'lucide-react';
import { TICKET_STATUS } from '../../utils/constants.js';
import { formatTime } from '../../utils/format.js';
import { getOrderedWaitingQueue } from '../../utils/queueEstimation.js';
import { useClinicStore } from '../../store/clinicStore.js';
import { useI18n } from '../../hooks/useI18n.js';
import { useAsyncAction } from '../../hooks/useAsyncAction.js';
import { PageHeader } from '../../components/common/PageHeader.jsx';
import { Card, CardBody, CardHeader } from '../../components/common/Card.jsx';
import { Button } from '../../components/common/Button.jsx';
import { ConfirmationDialog } from '../../components/common/Dialog.jsx';
import { EmptyState } from '../../components/common/EmptyState.jsx';
import { ReasonBadge, StatusBadge } from '../../components/common/Badge.jsx';
import { MetricStrip } from '../../components/dashboard/MetricStrip.jsx';
import { QueueDistribution } from '../../components/dashboard/QueueDistribution.jsx';
import { EstimateNote } from '../../components/dashboard/EstimateNote.jsx';

export function DoctorDashboardPage() {
  const { t, language } = useI18n();
  const { execute, pending } = useAsyncAction();

  const tickets = useClinicStore((state) => state.tickets);
  const activeDayId = useClinicStore((state) => state.activeDayId);
  const stats = useClinicStore((state) => state.stats);
  const transitionTicket = useClinicStore((state) => state.transitionTicket);

  const [confirmAction, setConfirmAction] = useState(null);

  const dayTickets = tickets.filter((ticket) => ticket.dayId === activeDayId);
  const inConsultation =
    dayTickets.find((t) => t.status === TICKET_STATUS.EN_CONSULTATION) ?? null;
  const called = dayTickets.find((t) => t.status === TICKET_STATUS.APPELE) ?? null;
  const waiting = getOrderedWaitingQueue(dayTickets);
  const nextPatient = waiting[0] ?? null;

  const handleConfirm = async () => {
    if (!confirmAction) return;
    const { ticket, type } = confirmAction;
    const result = await execute(
      () =>
        transitionTicket(
          ticket.id,
          type === 'start' ? TICKET_STATUS.EN_CONSULTATION : TICKET_STATUS.TERMINE,
        ),
      type === 'start'
        ? t('doctor.consultationStarted', { number: ticket.number })
        : t('doctor.consultationCompleted', { number: ticket.number }),
    );
    if (result) setConfirmAction(null);
  };

  const metrics = [
    {
      label: t('doctor.waitingCount'),
      value: stats.waiting,
      Icon: Users,
      iconClassName: 'text-clinical-slate',
    },
    {
      label: t('status.APPELE'),
      value: stats.called,
      Icon: BellRing,
      iconClassName: 'text-clinical-amber',
    },
    {
      label: t('status.EN_CONSULTATION'),
      value: stats.inConsultation,
      Icon: Stethoscope,
      iconClassName: 'text-teal-700',
    },
    {
      label: t('doctor.completedToday'),
      value: stats.completed,
      Icon: CheckCircle2,
      iconClassName: 'text-clinical-green',
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title={t('doctor.dashboardTitle')}
        subtitle={t('doctor.dashboardSubtitle')}
        actions={
          <Button as={Link} to="/doctor/consultations" icon={ListOrdered}>
            {t('doctor.viewWaitingQueue')}
          </Button>
        }
      />

      <MetricStrip items={metrics} />

      <div className="grid gap-5 xl:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)]">
        <div className="space-y-5">
          {/* Current patient: visually prominent without decorative noise */}
          <Card className="border-s-4 border-s-teal-600">
            <CardHeader
              title={t('doctor.currentPatient')}
              subtitle={
                inConsultation
                  ? t('doctor.consultationOngoing', {
                      name: inConsultation.patientName,
                    })
                  : t('doctor.noConsultationPatient')
              }
              actions={inConsultation ? <StatusBadge status={inConsultation.status} /> : null}
            />
            <CardBody>
              {inConsultation ? (
                <div className="space-y-5">
                  <div className="flex flex-wrap items-start justify-between gap-4">
                    <div>
                      <p className="font-mono text-2xl font-semibold tracking-tight text-navy-900">
                        {inConsultation.number}
                      </p>
                      <p className="mt-1 text-base font-semibold text-navy-900">
                        {inConsultation.patientName}
                      </p>
                      <div className="mt-2 flex flex-wrap items-center gap-2">
                        <ReasonBadge reasonKey={inConsultation.reasonKey} />
                        <span className="text-xs text-ink-muted">
                          {inConsultation.doctorName} · {inConsultation.room}
                        </span>
                      </div>
                    </div>
                    {called ? (
                      <div className="rounded-md border border-line bg-canvas/60 px-3.5 py-2.5 text-xs">
                        <p className="data-label">{t('doctor.calledWaitingStart')}</p>
                        <p className="mt-0.5 font-semibold text-navy-900">
                          {called.number} · {called.patientName}
                        </p>
                      </div>
                    ) : null}
                  </div>

                  <div className="flex flex-wrap gap-2 border-t border-line pt-4">
                    <Button
                      icon={CheckCircle2}
                      onClick={() =>
                        setConfirmAction({ ticket: inConsultation, type: 'complete' })
                      }
                    >
                      {t('doctor.completeConsultation')}
                    </Button>
                    <Button as={Link} to="/doctor/consultations" variant="secondary">
                      {t('doctor.viewWaitingQueue')}
                    </Button>
                  </div>
                </div>
              ) : called ? (
                <div className="space-y-4">
                  <div>
                    <p className="font-mono text-xl font-semibold text-navy-900">
                      {called.number}
                    </p>
                    <p className="mt-1 text-sm font-medium text-navy-900">
                      {called.patientName}
                    </p>
                    <p className="mt-1 text-xs text-ink-muted">
                      {t('doctor.consultationReady')}
                    </p>
                  </div>
                  <Button
                    icon={Play}
                    onClick={() => setConfirmAction({ ticket: called, type: 'start' })}
                  >
                    {t('doctor.startConsultation')}
                  </Button>
                </div>
              ) : (
                <EmptyState
                  compact
                  icon={Stethoscope}
                  title={t('doctor.noConsultationPatient')}
                  description={t('doctor.noCalledPatient')}
                />
              )}
            </CardBody>
          </Card>

          {called && inConsultation ? (
            <Card>
              <CardHeader
                title={t('doctor.calledWaitingStart')}
                actions={<StatusBadge status={called.status} />}
              />
              <CardBody className="flex flex-wrap items-center justify-between gap-4">
                <div>
                  <p className="font-mono text-lg font-semibold text-navy-900">
                    {called.number}
                  </p>
                  <p className="text-sm font-medium text-navy-900">{called.patientName}</p>
                  <p className="mt-0.5 text-xs text-ink-muted">
                    {t('doctor.calledBySecretary')} ·{' '}
                    {called.calledAt ? formatTime(called.calledAt, language) : ''}
                  </p>
                </div>
                <Button
                  icon={Play}
                  onClick={() => setConfirmAction({ ticket: called, type: 'start' })}
                >
                  {t('doctor.startConsultation')}
                </Button>
              </CardBody>
            </Card>
          ) : null}
        </div>

        <div className="space-y-5">
          <Card>
            <CardHeader title={t('doctor.nextPatient')} />
            <CardBody>
              {nextPatient ? (
                <div className="space-y-3">
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <p className="font-mono text-lg font-semibold text-navy-900">
                        {nextPatient.number}
                      </p>
                      <p className="text-sm font-medium text-navy-900">
                        {nextPatient.patientName}
                      </p>
                      <div className="mt-2">
                        <ReasonBadge reasonKey={nextPatient.reasonKey} />
                      </div>
                    </div>
                    <span className="flex items-center gap-1 text-xs font-semibold text-teal-700">
                      <Clock3 className="h-3.5 w-3.5" />
                      {formatTime(nextPatient.estimatedAt, language)}
                    </span>
                  </div>
                  <Link
                    to="/doctor/consultations"
                    className="inline-flex items-center gap-1 text-xs font-medium text-teal-700 hover:underline"
                  >
                    {t('doctor.viewWaitingQueue')}
                    <ArrowRight className="h-3.5 w-3.5 rtl:rotate-180" />
                  </Link>
                </div>
              ) : (
                <p className="text-xs text-ink-muted">{t('doctor.noNextPatient')}</p>
              )}
            </CardBody>
          </Card>

          <Card>
            <CardHeader title={t('doctor.todayStats')} />
            <CardBody>
              <QueueDistribution stats={stats} />
              <EstimateNote className="mt-4 border-t border-line pt-3" />
            </CardBody>
          </Card>
        </div>
      </div>

      <ConfirmationDialog
        open={Boolean(confirmAction)}
        onClose={() => setConfirmAction(null)}
        onConfirm={handleConfirm}
        loading={pending}
        title={
          confirmAction?.type === 'start'
            ? t('doctor.startConsultation')
            : t('doctor.completeConsultation')
        }
        body={
          confirmAction
            ? confirmAction.type === 'start'
              ? t('doctor.startConfirm', {
                  name: confirmAction.ticket.patientName,
                })
              : t('doctor.completeConfirm', {
                  name: confirmAction.ticket.patientName,
                })
            : ''
        }
        confirmLabel={
          confirmAction?.type === 'start'
            ? t('doctor.startConsultation')
            : t('doctor.completeConsultation')
        }
      />
    </div>
  );
}
