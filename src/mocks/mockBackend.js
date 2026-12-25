import { DAY_STATUS, REASONS, ROLES, TICKET_STATUS } from '../utils/constants.js';
import { ApiError } from '../utils/errors.js';
import { assertTransition } from '../utils/ticketStateMachine.js';
import { estimateQueue, getNextTicketNumber } from '../utils/queueEstimation.js';
import {
  clinic,
  consultationDays as seedDays,
  doctors,
  patients as seedPatients,
  specialties,
  tickets as seedTickets,
  users as seedUsers,
} from './seedData.js';

/**
 * ISOLATED IN-MEMORY MOCK BACKEND.
 *
 * Every function below corresponds 1:1 to a future FastAPI endpoint. It is
 * the ONLY place where mock state transitions happen. Components and stores
 * never mutate seed data directly.
 *
 * The frontend estimator is illustrative only; production estimates will be
 * computed and returned by the backend.
 */
const clone = (value) => structuredClone(value);
const MOCK_STATE_KEY = 'dz_medqueue_mock_state';

function loadInitialState() {
  try {
    const raw = window.sessionStorage.getItem(MOCK_STATE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw);
      if (Array.isArray(parsed.tickets) && Array.isArray(parsed.days)) return parsed;
    }
  } catch {
    // Ignore storage errors and fall back to the seed data.
  }
  return createInitialState();
}

function persistState() {
  try {
    window.sessionStorage.setItem(MOCK_STATE_KEY, JSON.stringify(state));
  } catch {
    // Demo persistence is best-effort only.
  }
}

let state = loadInitialState();

function createInitialState() {
  return {
    clinic: clone(clinic),
    specialties: clone(specialties),
    doctors: clone(doctors),
    days: clone(seedDays),
    patients: clone(seedPatients),
    users: clone(seedUsers),
    tickets: clone(seedTickets),
  };
}

function latency() {
  const configured = Number(import.meta.env.VITE_MOCK_LATENCY_MS ?? 220);
  const ms = Number.isFinite(configured) ? Math.max(0, configured) : 220;
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function issueToken(user) {
  // Self-describing mock token: survives dev HMR / mock state resets without
  // invalidating a demo session stored in localStorage. Real JWTs replace this.
  return `mock.${user.role.toLowerCase()}.${user.id}.${Date.now()}`;
}

function requireUser(token) {
  const userId = /^mock\.[a-z]+\.([^.]+)\./.exec(String(token ?? ''))?.[1];
  const user = state.users.find((candidate) => candidate.id === userId);
  if (!user) {
    throw new ApiError(401, 'UNAUTHORIZED');
  }
  return user;
}

function publicUser(user) {
  const { password: _password, ...safe } = user;
  return safe;
}

function requireRole(token, allowedRoles) {
  const user = requireUser(token);
  if (!allowedRoles.includes(user.role)) {
    throw new ApiError(403, 'FORBIDDEN');
  }
  return user;
}

function getOpenDay() {
  return state.days.find((day) => day.status === DAY_STATUS.OUVERTE) ?? null;
}

function requireOpenDay() {
  const day = getOpenDay();
  if (!day) throw new ApiError(409, 'DAY_NOT_OPEN');
  return day;
}

function decorateTickets(tickets) {
  // Estimate against the entire queue so a single returned ticket always has
  // the same patientsAhead/estimatedAt as the full list.
  const estimatesById = new Map(
    estimateQueue(state.tickets, { now: Date.now() }).map((ticket) => [ticket.id, ticket]),
  );

  return tickets.map((requested) => {
    const ticket = estimatesById.get(requested.id) ?? requested;
    const patient = state.patients.find((p) => p.id === ticket.patientId);
    const doctor = state.doctors.find((d) => d.id === ticket.doctorId);
    const specialty = state.specialties.find((s) => s.id === ticket.specialtyId);
    return {
      ...ticket,
      patientName: patient?.fullName ?? 'Patient',
      patientPhone: patient?.phone ?? '',
      doctorName: doctor?.fullName ?? '',
      room: doctor?.room ?? '',
      specialtyNameFr: specialty?.nameFr ?? '',
      specialtyNameAr: specialty?.nameAr ?? '',
    };
  });
}

function getDayStats(dayId) {
  const scoped = state.tickets.filter((t) => t.dayId === dayId);
  const count = (status) => scoped.filter((t) => t.status === status).length;
  return {
    total: scoped.length,
    waiting: count(TICKET_STATUS.EN_ATTENTE),
    called: count(TICKET_STATUS.APPELE),
    inConsultation: count(TICKET_STATUS.EN_CONSULTATION),
    completed: count(TICKET_STATUS.TERMINE),
    absent: count(TICKET_STATUS.ABSENT),
  };
}

async function withLatency(fn) {
  await latency();
  return fn();
}

/* -------------------------------------------------------------------------- */
/* Auth — isolated so real JWT calls can replace these implementations         */
/* -------------------------------------------------------------------------- */

export const mockAuth = {
  login: ({ email, password }) =>
    withLatency(() => {
      const normalized = String(email ?? '')
        .trim()
        .toLowerCase();
      const user = state.users.find(
        (candidate) => candidate.email.toLowerCase() === normalized,
      );
      if (!user || user.password !== password) {
        throw new ApiError(401, 'UNAUTHORIZED');
      }
      return {
        accessToken: issueToken(user),
        tokenType: 'bearer',
        user: publicUser(user),
      };
    }),

  register: ({ fullName, email, password, phone }) =>
    withLatency(() => {
      const normalized = String(email ?? '')
        .trim()
        .toLowerCase();
      if (state.users.some((candidate) => candidate.email.toLowerCase() === normalized)) {
        throw new ApiError(409, 'CONFLICT', 'EMAIL_ALREADY_EXISTS');
      }
      const patient = {
        id: `pat-${Date.now()}`,
        fullName: String(fullName).trim(),
        phone: String(phone ?? '').trim(),
      };
      const user = {
        id: `usr-${Date.now()}`,
        fullName: patient.fullName,
        email: normalized,
        password,
        role: ROLES.PATIENT,
        patientId: patient.id,
      };
      state.patients.push(patient);
      state.users.push(user);
      persistState();
      return {
        accessToken: issueToken(user),
        tokenType: 'bearer',
        user: publicUser(user),
      };
    }),

  me: (token) =>
    withLatency(() => ({
      user: publicUser(requireUser(token)),
    })),
};

/* -------------------------------------------------------------------------- */
/* Clinic reference data & consultation days                                   */
/* -------------------------------------------------------------------------- */

export const mockClinic = {
  getBootstrap: (token) =>
    withLatency(() => {
      requireUser(token);
      return {
        clinic: clone(state.clinic),
        specialties: clone(state.specialties),
        doctors: clone(state.doctors),
        patients: clone(state.patients),
        days: clone(state.days).map((day) => ({
          ...day,
          stats: getDayStats(day.id),
        })),
        activeDayId: getOpenDay()?.id ?? state.days[0]?.id ?? null,
        tickets: decorateTickets(state.tickets),
        serverTime: new Date().toISOString(),
      };
    }),

  createDay: (token, { date }) =>
    withLatency(() => {
      const user = requireRole(token, [ROLES.SECRETARY]);
      if (state.days.some((day) => day.date === date)) {
        throw new ApiError(409, 'CONFLICT', 'DAY_ALREADY_EXISTS');
      }
      const day = {
        id: `day-${Date.now()}`,
        date,
        status: DAY_STATUS.PLANIFIEE,
        openedAt: null,
        closedAt: null,
        openedBy: user.id,
        label: 'Journée planifiée',
      };
      state.days = [day, ...state.days];
      persistState();
      return { day: { ...day, stats: getDayStats(day.id) } };
    }),

  openDay: (token, dayId) =>
    withLatency(() => {
      requireRole(token, [ROLES.SECRETARY]);
      const day = state.days.find((candidate) => candidate.id === dayId);
      if (!day) throw new ApiError(404, 'NOT_FOUND');
      if (day.status === DAY_STATUS.OUVERTE) {
        throw new ApiError(409, 'CONFLICT', 'DAY_ALREADY_OPEN');
      }
      day.status = DAY_STATUS.OUVERTE;
      day.openedAt = new Date().toISOString();
      day.label = 'Journée en cours';
      persistState();
      return { day: { ...day, stats: getDayStats(day.id) } };
    }),

  closeDay: (token, dayId) =>
    withLatency(() => {
      requireRole(token, [ROLES.SECRETARY]);
      const day = state.days.find((candidate) => candidate.id === dayId);
      if (!day) throw new ApiError(404, 'NOT_FOUND');
      if (day.status !== DAY_STATUS.OUVERTE) {
        throw new ApiError(409, 'CONFLICT', 'DAY_NOT_OPEN');
      }
      day.status = DAY_STATUS.FERMEE;
      day.closedAt = new Date().toISOString();
      day.label = 'Journée clôturée';
      persistState();
      return { day: { ...day, stats: getDayStats(day.id) } };
    }),
};

/* -------------------------------------------------------------------------- */
/* Tickets & queue operations                                                  */
/* -------------------------------------------------------------------------- */

export const mockQueue = {
  listTickets: (token, { dayId, status, search } = {}) =>
    withLatency(() => {
      requireUser(token);
      let tickets = state.tickets;
      if (dayId) tickets = tickets.filter((ticket) => ticket.dayId === dayId);
      if (status) tickets = tickets.filter((ticket) => ticket.status === status);
      if (search) {
        const needle = search.trim().toLowerCase();
        tickets = tickets.filter(
          (ticket) =>
            ticket.number.toLowerCase().includes(needle) ||
            state.patients
              .find((p) => p.id === ticket.patientId)
              ?.fullName.toLowerCase()
              .includes(needle),
        );
      }
      return {
        tickets: decorateTickets(tickets),
        stats: getDayStats(dayId ?? getOpenDay()?.id),
        serverTime: new Date().toISOString(),
      };
    }),

  createTicket: (token, payload) =>
    withLatency(() => {
      const user = requireUser(token);
      const day = requireOpenDay();
      const reason = REASONS[payload.reasonKey];
      if (!reason) throw new ApiError(422, 'VALIDATION_ERROR');

      let patientId = user.patientId;
      if (user.role !== ROLES.PATIENT) {
        // Secretary inserting a walk-in or emergency patient
        patientId = payload.patientId;
        if (!state.patients.some((p) => p.id === patientId)) {
          throw new ApiError(422, 'VALIDATION_ERROR');
        }
      }
      if (!patientId) throw new ApiError(422, 'VALIDATION_ERROR');

      const number = getNextTicketNumber(state.tickets);
      const sequence = Number.parseInt(number.replace(/\D/g, ''), 10);
      const nowIso = new Date().toISOString();
      const newTicket = {
        id: `tkt-${Date.now()}-${sequence}`,
        number,
        dayId: day.id,
        patientId,
        doctorId: payload.doctorId ?? state.doctors[0].id,
        specialtyId: payload.specialtyId ?? state.specialties[0].id,
        reasonKey: reason.key,
        status: TICKET_STATUS.EN_ATTENTE,
        createdAt: nowIso,
        calledAt: null,
        consultationStartedAt: null,
        completedAt: null,
        absenceMarkedAt: null,
        delayMinutes: 0,
        isEmergency: reason.priority,
        sequence,
      };
      state.tickets.push(newTicket);
      persistState();
      return {
        ticket: decorateTickets([newTicket])[0],
        tickets: decorateTickets(state.tickets),
      };
    }),

  transitionTicket: (token, ticketId, targetStatus) =>
    withLatency(() => {
      requireRole(token, [ROLES.SECRETARY, ROLES.DOCTOR]);
      const ticket = state.tickets.find((candidate) => candidate.id === ticketId);
      if (!ticket) throw new ApiError(404, 'NOT_FOUND');

      // Preliminary frontend validation; the backend must enforce this too.
      assertTransition(ticket.status, targetStatus);

      // Only the secretary calls / marks absent; only the doctor starts / completes.
      const user = requireUser(token);
      const secretaryActions = [TICKET_STATUS.APPELE, TICKET_STATUS.ABSENT];
      const doctorActions = [TICKET_STATUS.EN_CONSULTATION, TICKET_STATUS.TERMINE];
      if (
        (secretaryActions.includes(targetStatus) && user.role !== ROLES.SECRETARY) ||
        (doctorActions.includes(targetStatus) && user.role !== ROLES.DOCTOR)
      ) {
        throw new ApiError(403, 'FORBIDDEN');
      }

      const nowIso = new Date().toISOString();
      ticket.status = targetStatus;
      if (targetStatus === TICKET_STATUS.APPELE) ticket.calledAt = nowIso;
      if (targetStatus === TICKET_STATUS.EN_CONSULTATION) {
        ticket.consultationStartedAt = nowIso;
      }
      if (targetStatus === TICKET_STATUS.TERMINE) ticket.completedAt = nowIso;
      if (targetStatus === TICKET_STATUS.ABSENT) ticket.absenceMarkedAt = nowIso;

      persistState();
      return {
        ticket: decorateTickets([ticket])[0],
        tickets: decorateTickets(state.tickets),
      };
    }),

  /** Demonstration-only helper: simulate a delayed patient and cascade estimates. */
  setDelay: (token, ticketId, delayMinutes) =>
    withLatency(() => {
      requireUser(token);
      const ticket = state.tickets.find((candidate) => candidate.id === ticketId);
      if (!ticket) throw new ApiError(404, 'NOT_FOUND');
      ticket.delayMinutes = Math.max(0, Number(delayMinutes) || 0);
      persistState();
      return {
        ticket: decorateTickets([ticket])[0],
        tickets: decorateTickets(state.tickets),
      };
    }),

  resetDemo: (token) =>
    withLatency(() => {
      requireUser(token);
      state = createInitialState();
      persistState();
      return { ok: true };
    }),
};
