import { REASONS, TICKET_STATUS } from './constants.js';

/**
 * ISOLATED FRONTEND DEMONSTRATION OF CASCADE RE-ESTIMATION.
 *
 * The FastAPI backend will eventually compute authoritative estimates.
 * This pure function only mirrors the business rule so the UI can display
 * live, coherent times during the frontend-only development phase:
 * - Contrôle = 10 min, Consultation = 20 min, Urgence = priority at head
 * - Urgency tickets are sorted before standard waiting tickets
 * - A `delayMinutes` or an `ABSENT` status removes/shifts downstream times
 *
 * @param {Array<object>} tickets - Ticket objects from the store
 * @param {object} options
 * @param {number} [options.now=Date.now()] - Reference timestamp in ms
 * @returns {Array<object>} Tickets enriched with estimatedAt / patientsAhead / estimatedWaitMinutes / queueProgress
 */
export function estimateQueue(tickets, { now = Date.now() } = {}) {
  const waiting = tickets
    .filter((ticket) => ticket.status === TICKET_STATUS.EN_ATTENTE)
    .sort((a, b) => {
      const aPriority = REASONS[a.reasonKey]?.priority ? 0 : 1;
      const bPriority = REASONS[b.reasonKey]?.priority ? 0 : 1;
      if (aPriority !== bPriority) return aPriority - bPriority;
      return (
        new Date(a.createdAt).getTime() - new Date(b.createdAt).getTime() ||
        a.sequence - b.sequence
      );
    });

  let cursor = now;
  const estimates = new Map();

  waiting.forEach((ticket, index) => {
    const base =
      REASONS[ticket.reasonKey]?.durationMinutes ?? REASONS.CONSULTATION.durationMinutes;
    const duration = base + (ticket.delayMinutes ?? 0);
    const estimatedAt = cursor + duration * 60_000;

    estimates.set(ticket.id, {
      estimatedAt: new Date(estimatedAt).toISOString(),
      estimatedWaitMinutes: Math.max(1, Math.round((estimatedAt - now) / 60_000)),
      patientsAhead: index,
      queueProgress: Math.round((index / waiting.length) * 100),
      estimatedDurationMinutes: duration,
    });

    cursor = estimatedAt;
  });

  return tickets.map((ticket) => {
    if (estimates.has(ticket.id)) {
      return { ...ticket, ...estimates.get(ticket.id) };
    }
    const immediate =
      ticket.status === TICKET_STATUS.APPELE || ticket.status === TICKET_STATUS.EN_CONSULTATION;
    return {
      ...ticket,
      estimatedAt: immediate ? new Date(now).toISOString() : null,
      estimatedWaitMinutes: immediate ? 0 : null,
      patientsAhead: null,
      queueProgress: ticket.status === TICKET_STATUS.TERMINE ? 100 : null,
      estimatedDurationMinutes: REASONS[ticket.reasonKey]?.durationMinutes ?? 20,
    };
  });
}

/**
 * Returns the ordered waiting queue (urgency first, then registration order).
 */
export function getOrderedWaitingQueue(tickets) {
  return estimateQueue(tickets, { now: Date.now() })
    .filter((t) => t.status === TICKET_STATUS.EN_ATTENTE)
    .sort((a, b) => a.patientsAhead - b.patientsAhead);
}

/**
 * Calculates the next ticket number in the form MQ-XXXX.
 * @param {Array<object>} tickets
 * @returns {string}
 */
export function getNextTicketNumber(tickets) {
  const max = tickets.reduce((acc, ticket) => {
    const numeric = Number.parseInt(String(ticket.number || '').replace(/\D/g, ''), 10);
    return Number.isFinite(numeric) ? Math.max(acc, numeric) : acc;
  }, 2400);
  return `MQ-${max + 1}`;
}
