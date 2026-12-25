import { useMemo } from 'react';
import { useAuthStore } from '../store/authStore.js';
import { useClinicStore } from '../store/clinicStore.js';
import { isActiveStatus } from '../utils/ticketStateMachine.js';

/** Returns the signed-in patient's active ticket, latest ticket and history. */
export function useMyTickets() {
  const patientId = useAuthStore((state) => state.user?.patientId);
  const tickets = useClinicStore((state) => state.tickets);

  return useMemo(() => {
    const mine = tickets
      .filter((ticket) => ticket.patientId === patientId)
      .sort((a, b) => b.sequence - a.sequence);
    const active = mine.find((ticket) => isActiveStatus(ticket.status)) ?? null;
    return {
      active,
      latest: active ?? mine[0] ?? null,
      history: mine,
    };
  }, [patientId, tickets]);
}
