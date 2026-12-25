import { ApiError } from './errors.js';
import { TICKET_STATUS } from './constants.js';

/**
 * Strict ticket state machine (spec: Projet 2, contrainte ii).
 *
 * EN_ATTENTE -> APPELE -> EN_CONSULTATION -> TERMINE
 * EN_ATTENTE | APPELE -> ABSENT
 *
 * This module is purely declarative and side-effect free. It is used by the
 * frontend to hide or disable invalid actions, while the FastAPI backend must
 * enforce the exact same transitions atomically in the database.
 */
export const ALLOWED_TRANSITIONS = {
  [TICKET_STATUS.EN_ATTENTE]: [TICKET_STATUS.APPELE, TICKET_STATUS.ABSENT],
  [TICKET_STATUS.APPELE]: [TICKET_STATUS.EN_CONSULTATION, TICKET_STATUS.ABSENT],
  [TICKET_STATUS.EN_CONSULTATION]: [TICKET_STATUS.TERMINE],
  [TICKET_STATUS.TERMINE]: [],
  [TICKET_STATUS.ABSENT]: [],
};

export function getAllowedNextStates(status) {
  return ALLOWED_TRANSITIONS[status] ?? [];
}

export function canTransition(from, to) {
  return getAllowedNextStates(from).includes(to);
}

export function isTerminalStatus(status) {
  return getAllowedNextStates(status).length === 0;
}

export function isActiveStatus(status) {
  return (
    status === TICKET_STATUS.EN_ATTENTE ||
    status === TICKET_STATUS.APPELE ||
    status === TICKET_STATUS.EN_CONSULTATION
  );
}

/**
 * Preliminary frontend guard. Throws a 409 ApiError on an illegal transition;
 * never used as a security boundary (the backend owns enforcement).
 *
 * @param {string} from - Current ticket status
 * @param {string} to - Requested next status
 * @returns {string} The validated target status
 */
export function assertTransition(from, to) {
  if (!canTransition(from, to)) {
    throw new ApiError(409, 'TICKET_TRANSITION_INVALID', {
      from,
      to,
      allowed: getAllowedNextStates(from),
    });
  }
  return to;
}
