import { useEffect, useMemo, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { BellRing, Printer, Radio, Ticket as TicketIcon, TrendingDown } from 'lucide-react';
import { TICKET_STATUS } from '../../utils/constants.js';
import { formatTime } from '../../utils/format.js';
import { useMyTickets } from '../../hooks/useMyTickets.js';
import { useClinicStore } from '../../store/clinicStore.js';
import { useI18n } from '../../hooks/useI18n.js';
import { PageHeader } from '../../components/common/PageHeader.jsx';
import { Card, CardBody, CardHeader } from '../../components/common/Card.jsx';
import { Button } from '../../components/common/Button.jsx';
import { EmptyState } from '../../components/common/EmptyState.jsx';
import { TicketCard } from '../../components/tickets/TicketCard.jsx';
import { StatusTimeline } from '../../components/queue/StatusTimeline.jsx';
import { EstimateNote } from '../../components/dashboard/EstimateNote.jsx';

const INSTRUCTION_KEY = {
  [TICKET_STATUS.EN_ATTENTE]: null,
  [TICKET_STATUS.APPELE]: 'patient.calledInstruction',
  [TICKET_STATUS.EN_CONSULTATION]: 'patient.consultationInstruction',
  [TICKET_STATUS.TERMINE]: 'patient.doneInstruction',
  [TICKET_STATUS.ABSENT]: 'patient.absentInstruction',
};

const INSTRUCTION_TONE = {
  [TICKET_STATUS.APPELE]: 'border-clinical-amber/30 bg-clinical-amberBg text-clinical-amber',
  [TICKET_STATUS.EN_CONSULTATION]: 'border-teal-200 bg-teal-50 text-teal-700',
  [TICKET_STATUS.TERMINE]: 'border-clinical-green/25 bg-clinical-greenBg text-clinical-green',
  [TICKET_STATUS.ABSENT]: 'border-clinical-red/25 bg-clinical-redBg text-clinical-red',
};

export function MyTicketPage() {
  const { t, language } = useI18n();
  const { latest } = useMyTickets();
  const days = useClinicStore((state) => state.days);
  const activeDayId = useClinicStore((state) => state.activeDayId);
  const clinic = useClinicStore((state) => state.clinic);
  const lastSyncedAt = useClinicStore((state) => state.lastSyncedAt);
  const tickets = useClinicStore((state) => state.tickets);
  const activeDay = days.find((day) => day.id === activeDayId);
  const totalWaiting = useMemo(
    () =>
      tickets.filter(
        (ticket) => ticket.dayId === activeDayId && ticket.status === TICKET_STATUS.EN_ATTENTE,
      ).length,
    [tickets, activeDayId],
  );

  const previousPosition = useRef(latest?.patientsAhead);
  const [positionChanged, setPositionChanged] = useState(false);
  const position = latest?.patientsAhead;

  useEffect(() => {
    if (previousPosition.current !== undefined && position !== undefined) {
      if (previousPosition.current !== position) {
        setPositionChanged(true);
        const timeout = window.setTimeout(() => setPositionChanged(false), 5000);
        previousPosition.current = position;
        return () => window.clearTimeout(timeout);
      }
    }
    previousPosition.current = position;
    return undefined;
  }, [position]);

  const instructionKey = latest ? INSTRUCTION_KEY[latest.status] : null;
  const progress =
    totalWaiting > 0 && latest?.patientsAhead !== null && latest?.patientsAhead !== undefined
      ? Math.round(((totalWaiting - latest.patientsAhead) / totalWaiting) * 100)
      : 0;

  return (
    <div className="space-y-5">
      <PageHeader
        title={t('patient.myTicketTitle')}
        subtitle={t('patient.liveTracking')}
        actions={
          latest ? (
            <>
              <Button
                variant="secondary"
                icon={Printer}
                onClick={() => window.print()}
                className="no-print"
              >
                {t('patient.printTicket')}
              </Button>
              <Button as={Link} to="/patient/tickets/new" icon={TicketIcon}>
                {t('common.newTicket')}
              </Button>
            </>
          ) : null
        }
      />

      {!latest ? (
        <Card>
          <EmptyState
            icon={TicketIcon}
            title={t('patient.noTicketTitle')}
            description={t('patient.noTicketBody')}
            action={
              <Button as={Link} to="/patient/tickets/new" icon={TicketIcon}>
                {t('common.newTicket')}
              </Button>
            }
          />
        </Card>
      ) : (
        <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_320px]">
          <div className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-ink-muted">
              <span className="inline-flex items-center gap-1.5 font-medium text-clinical-green">
                <Radio className="h-3.5 w-3.5" />
                {t('common.live')}
              </span>
              {lastSyncedAt ? (
                <span>
                  {t('common.time')} : {formatTime(lastSyncedAt, language)}
                </span>
              ) : null}
            </div>

            {instructionKey ? (
              <div
                className={`flex items-start gap-2.5 rounded-card border px-4 py-3 text-xs font-medium ${INSTRUCTION_TONE[latest.status]}`}
              >
                <BellRing className="mt-0.5 h-4 w-4 shrink-0" />
                <p>{t(instructionKey)}</p>
              </div>
            ) : null}

            <TicketCard ticket={latest} day={activeDay} clinicName={clinic?.name} />
            <EstimateNote />
          </div>

          <div className="space-y-4">
            <Card>
              <CardHeader title={t('patient.yourPosition')} />
              <CardBody className="space-y-4">
                {positionChanged ? (
                  <div className="flex items-center gap-2 rounded-md bg-teal-50 px-3 py-2 text-xs font-medium text-teal-700">
                    <TrendingDown className="h-3.5 w-3.5" />
                    {t('patient.queueUpdated')}
                  </div>
                ) : null}

                <div>
                  <p className="data-label">{t('patient.yourPosition')}</p>
                  <p className="mt-1 text-2xl font-semibold text-navy-900">
                    {latest.patientsAhead !== null && latest.patientsAhead !== undefined
                      ? t('patient.positionLabel', {
                          position: latest.patientsAhead + 1,
                          total: totalWaiting,
                        })
                      : t(`status.${latest.status}`)}
                  </p>
                </div>

                <div>
                  <div className="mb-1.5 flex justify-between text-[11px] text-ink-muted">
                    <span>{t('common.patientsAhead')}</span>
                    <span className="font-semibold text-navy-900">
                      {latest.patientsAhead ?? '—'}
                    </span>
                  </div>
                  <div className="h-2 overflow-hidden rounded-full bg-canvas">
                    <div
                      className="h-full rounded-full bg-teal-600 transition-[width] duration-300"
                      style={{ width: `${progress}%` }}
                    />
                  </div>
                </div>
              </CardBody>
            </Card>

            <Card>
              <CardHeader title={t('common.status')} />
              <CardBody>
                <StatusTimeline status={latest.status} />
              </CardBody>
            </Card>
          </div>
        </div>
      )}
    </div>
  );
}
