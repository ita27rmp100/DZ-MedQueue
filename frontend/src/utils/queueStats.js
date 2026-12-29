import { TICKET_STATUS } from './constants.js';

/**
 * Display-only aggregation of tickets already returned by the API/mock layer.
 * The backend remains responsible for authoritative statistics.
 */
export function computeDayStats(tickets, dayId = null) {
  const scoped = dayId ? tickets.filter((ticket) => ticket.dayId === dayId) : tickets;
  const count = (status) => scoped.filter((ticket) => ticket.status === status).length;
  return {
    total: scoped.length,
    waiting: count(TICKET_STATUS.EN_ATTENTE),
    called: count(TICKET_STATUS.APPELE),
    inConsultation: count(TICKET_STATUS.EN_CONSULTATION),
    completed: count(TICKET_STATUS.TERMINE),
    absent: count(TICKET_STATUS.ABSENT),
  };
}
