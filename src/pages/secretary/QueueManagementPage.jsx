import { useMemo, useState } from 'react';
import { AlertCircle, Zap } from 'lucide-react';
import { DAY_STATUS, ROLES } from '../../utils/constants.js';
import { useClinicStore } from '../../store/clinicStore.js';
import { useI18n } from '../../hooks/useI18n.js';
import { useToast } from '../../hooks/useToast.js';
import { useAsyncAction } from '../../hooks/useAsyncAction.js';
import { PageHeader } from '../../components/common/PageHeader.jsx';
import { Card } from '../../components/common/Card.jsx';
import { Button } from '../../components/common/Button.jsx';
import { Dialog, ConfirmationDialog } from '../../components/common/Dialog.jsx';
import { QueueFilters } from '../../components/queue/QueueFilters.jsx';
import { QueueTable } from '../../components/queue/QueueTable.jsx';
import { TicketDetailsDialog } from '../../components/tickets/TicketDetailsDialog.jsx';
import { EmergencyTicketForm } from '../../components/forms/EmergencyTicketForm.jsx';
import { EstimateNote } from '../../components/dashboard/EstimateNote.jsx';

export function QueueManagementPage() {
  const { t } = useI18n();
  const { notify } = useToast();
  const { execute, pending } = useAsyncAction();

  const tickets = useClinicStore((state) => state.tickets);
  const days = useClinicStore((state) => state.days);
  const activeDayId = useClinicStore((state) => state.activeDayId);
  const patients = useClinicStore((state) => state.patients);
  const doctors = useClinicStore((state) => state.doctors);
  const loading = useClinicStore((state) => state.loading);
  const refresh = useClinicStore((state) => state.refresh);
  const createTicket = useClinicStore((state) => state.createTicket);
  const transitionTicket = useClinicStore((state) => state.transitionTicket);
  const setTicketDelay = useClinicStore((state) => state.setTicketDelay);

  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [pendingAction, setPendingAction] = useState(null);
  const [detailTicket, setDetailTicket] = useState(null);
  const [emergencyOpen, setEmergencyOpen] = useState(false);

  const activeDay = days.find((day) => day.id === activeDayId);
  const isDayOpen = activeDay?.status === DAY_STATUS.OUVERTE;

  const filteredTickets = useMemo(() => {
    const needle = search.trim().toLowerCase();
    return tickets
      .filter((ticket) => ticket.dayId === activeDayId)
      .filter((ticket) => !statusFilter || ticket.status === statusFilter)
      .filter(
        (ticket) =>
          !needle ||
          ticket.number.toLowerCase().includes(needle) ||
          ticket.patientName.toLowerCase().includes(needle),
      )
      .sort((a, b) => {
        const aAhead = a.patientsAhead ?? 999;
        const bAhead = b.patientsAhead ?? 999;
        return aAhead - bAhead || a.sequence - b.sequence;
      });
  }, [tickets, activeDayId, statusFilter, search]);

  const handleAction = async (ticket, type) => {
    if (type === 'delay') {
      await execute(
        () => setTicketDelay(ticket.id, (ticket.delayMinutes ?? 0) + 10),
        t('secretary.delaySuccess'),
      );
      return;
    }
    setPendingAction({ ticket, type });
  };

  const handleConfirmAction = async () => {
    if (!pendingAction) return;
    const { ticket, type } = pendingAction;
    const targetStatus = type === 'call' ? 'APPELE' : 'ABSENT';
    const result = await execute(
      () => transitionTicket(ticket.id, targetStatus),
      type === 'call'
        ? t('secretary.callSuccess', { number: ticket.number })
        : t('secretary.absentSuccess', { number: ticket.number }),
    );
    if (result) setPendingAction(null);
  };

  const handleEmergency = async (payload) => {
    const ticket = await execute(() =>
      createTicket({
        ...payload,
        specialtyId: doctors.find((d) => d.id === payload.doctorId)?.specialtyId,
      }),
    );
    if (ticket) {
      setEmergencyOpen(false);
      notify(t('secretary.emergencyCreated', { number: ticket.number }), 'success');
    }
  };

  const confirmBody = pendingAction
    ? pendingAction.type === 'call'
      ? t('secretary.confirmCallBody', {
          number: pendingAction.ticket.number,
          name: pendingAction.ticket.patientName,
        })
      : t('secretary.confirmAbsentBody', {
          number: pendingAction.ticket.number,
        })
    : '';

  return (
    <div className="space-y-5">
      <PageHeader
        title={t('secretary.queueTitle')}
        subtitle={t('secretary.queueSubtitle')}
        actions={
          <Button
            icon={Zap}
            variant="danger"
            disabled={!isDayOpen}
            onClick={() => setEmergencyOpen(true)}
          >
            {t('secretary.insertEmergency')}
          </Button>
        }
      />

      {!isDayOpen ? (
        <div className="flex items-center gap-2.5 rounded-card border border-clinical-amber/25 bg-clinical-amberBg px-4 py-3 text-xs font-medium text-clinical-amber">
          <AlertCircle className="h-4 w-4 shrink-0" />
          {t('secretary.noOpenDay')}
        </div>
      ) : null}

      <Card>
        <QueueFilters
          search={search}
          onSearchChange={setSearch}
          status={statusFilter}
          onStatusChange={setStatusFilter}
          onRefresh={() => refresh()}
          refreshing={loading}
        />
        <QueueTable
          tickets={filteredTickets}
          loading={loading && !tickets.length}
          role={ROLES.SECRETARY}
          onAction={handleAction}
          onViewDetails={setDetailTicket}
          emptyTitle={t('secretary.noTickets')}
        />
      </Card>

      <EstimateNote />

      <ConfirmationDialog
        open={Boolean(pendingAction)}
        onClose={() => setPendingAction(null)}
        onConfirm={handleConfirmAction}
        loading={pending}
        title={
          pendingAction?.type === 'call'
            ? t('secretary.confirmCall')
            : t('secretary.confirmAbsent')
        }
        body={confirmBody}
        tone={pendingAction?.type === 'absent' ? 'danger' : 'primary'}
        confirmLabel={
          pendingAction?.type === 'call'
            ? t('secretary.callPatient')
            : t('secretary.markAbsent')
        }
      />

      <Dialog
        open={emergencyOpen}
        onClose={() => setEmergencyOpen(false)}
        title={t('secretary.emergencyTitle')}
        size="md"
      >
        <EmergencyTicketForm
          patients={patients}
          doctors={doctors}
          onSubmit={handleEmergency}
          pending={pending}
        />
      </Dialog>

      <TicketDetailsDialog
        ticket={detailTicket}
        days={days}
        onClose={() => setDetailTicket(null)}
      />
    </div>
  );
}
