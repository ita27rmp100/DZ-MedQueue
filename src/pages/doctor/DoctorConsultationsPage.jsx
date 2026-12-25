import { useState } from 'react';
import { BellRing, CheckCircle2, Clock3, Play, Stethoscope } from 'lucide-react';
import { ROLES, TICKET_STATUS } from '../../utils/constants.js';
import { formatTime } from '../../utils/format.js';
import { getOrderedWaitingQueue } from '../../utils/queueEstimation.js';
import { useClinicStore } from '../../store/clinicStore.js';
import { useI18n } from '../../hooks/useI18n.js';
import { useAsyncAction } from '../../hooks/useAsyncAction.js';
import { PageHeader } from '../../components/common/PageHeader.jsx';
import { Card, CardBody, CardHeader } from '../../components/common/Card.jsx';
import { Button } from '../../components/common/Button.jsx';
import { ConfirmationDialog } from '../../components/common/Dialog.jsx';
import { StatusBadge } from '../../components/common/Badge.jsx';
import { QueueTable } from '../../components/queue/QueueTable.jsx';
import { TicketDetailsDialog } from '../../components/tickets/TicketDetailsDialog.jsx';
import { EstimateNote } from '../../components/dashboard/EstimateNote.jsx';

export function DoctorConsultationsPage() {
  const { t, language } = useI18n();
  const { execute, pending } = useAsyncAction();

  const tickets = useClinicStore((state) => state.tickets);
  const days = useClinicStore((state) => state.days);
  const activeDayId = useClinicStore((state) => state.activeDayId);
  const loading = useClinicStore((state) => state.loading);
  const transitionTicket = useClinicStore((state) => state.transitionTicket);

  const [confirmAction, setConfirmAction] = useState(null);
  const [detailTicket, setDetailTicket] = useState(null);

  const dayTickets = tickets.filter((ticket) => ticket.dayId === activeDayId);
  const inConsultation =
    dayTickets.find((t) => t.status === TICKET_STATUS.EN_CONSULTATION) ?? null;
  const called = dayTickets.find((t) => t.status === TICKET_STATUS.APPELE) ?? null;
  const waiting = getOrderedWaitingQueue(dayTickets);

  const handleAction = (ticket, type) => {
    if (type === 'start' || type === 'complete') {
      setConfirmAction({ ticket, type });
    }
  };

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

  return (
    <div className="space-y-5">
      <PageHeader
        title={t('doctor.consultationControlsTitle')}
        subtitle={t('doctor.dashboardSubtitle')}
      />

      <div className="grid gap-4 md:grid-cols-2">
        <Card className="border-s-4 border-s-teal-600">
          <CardHeader
            title={t('doctor.currentPatient')}
            actions={inConsultation ? <StatusBadge status={inConsultation.status} /> : null}
          />
          <CardBody className="space-y-4">
            {inConsultation ? (
              <>
                <div>
                  <p className="font-mono text-xl font-semibold text-navy-900">
                    {inConsultation.number}
                  </p>
                  <p className="mt-0.5 text-sm font-semibold text-navy-900">
                    {inConsultation.patientName}
                  </p>
                  <p className="mt-1 text-xs text-ink-muted">
                    {t(`reasons.${inConsultation.reasonKey.toLowerCase()}`)} ·{' '}
                    {inConsultation.room}
                  </p>
                </div>
                <Button
                  icon={CheckCircle2}
                  onClick={() => setConfirmAction({ ticket: inConsultation, type: 'complete' })}
                >
                  {t('doctor.completeConsultation')}
                </Button>
              </>
            ) : (
              <p className="flex items-center gap-2 text-xs text-ink-muted">
                <Stethoscope className="h-4 w-4 text-ink-subtle" />
                {t('doctor.noConsultationPatient')}
              </p>
            )}
          </CardBody>
        </Card>

        <Card>
          <CardHeader
            title={t('doctor.calledWaitingStart')}
            actions={called ? <StatusBadge status={called.status} /> : null}
          />
          <CardBody className="space-y-4">
            {called ? (
              <>
                <div>
                  <p className="font-mono text-xl font-semibold text-navy-900">
                    {called.number}
                  </p>
                  <p className="mt-0.5 text-sm font-semibold text-navy-900">
                    {called.patientName}
                  </p>
                  <p className="mt-1 flex items-center gap-1.5 text-xs text-ink-muted">
                    <BellRing className="h-3.5 w-3.5 text-clinical-amber" />
                    {called.calledAt
                      ? formatTime(called.calledAt, language)
                      : t('doctor.calledBySecretary')}
                  </p>
                </div>
                <Button
                  icon={Play}
                  onClick={() => setConfirmAction({ ticket: called, type: 'start' })}
                >
                  {t('doctor.startConsultation')}
                </Button>
              </>
            ) : (
              <p className="flex items-center gap-2 text-xs text-ink-muted">
                <Clock3 className="h-4 w-4 text-ink-subtle" />
                {t('doctor.noCalledPatient')}
              </p>
            )}
          </CardBody>
        </Card>
      </div>

      <Card>
        <CardHeader
          title={t('doctor.waitingQueueTitle')}
          subtitle={`${t('doctor.waitingCount')} : ${waiting.length}`}
        />
        <QueueTable
          tickets={waiting}
          loading={loading && !dayTickets.length}
          role={ROLES.DOCTOR}
          onAction={handleAction}
          onViewDetails={setDetailTicket}
          emptyTitle={t('doctor.noPatientsWaiting')}
        />
      </Card>

      <EstimateNote />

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

      <TicketDetailsDialog
        ticket={detailTicket}
        days={days}
        onClose={() => setDetailTicket(null)}
      />
    </div>
  );
}
