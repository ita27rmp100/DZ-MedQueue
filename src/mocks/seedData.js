import specialtiesCsv from './specialties.csv?raw';
import { DAY_STATUS, ROLES, TICKET_STATUS } from '../utils/constants.js';

/**
 * Normalized medical specialties imported from a CSV file, matching the
 * specification's "import initial d'un CSV normalisé de spécialités médicales
 * et durées moyennes". No external service or paid dependency is required.
 */
export function parseSpecialtiesCsv(csvText) {
  return csvText
    .trim()
    .split(/\r?\n/)
    .slice(1)
    .map((line) => {
      const [code, nameFr, nameAr, defaultReason, durationMinutes] = line.split(',');
      return {
        id: code,
        code,
        nameFr,
        nameAr,
        defaultReason,
        defaultDurationMinutes: Number(durationMinutes),
      };
    });
}

export const specialties = parseSpecialtiesCsv(specialtiesCsv);

export const clinic = {
  id: 'clinic-el-djazair',
  name: 'Cabinet Médical El Djazair',
  address: '12, Rue Didouche Mourad — Alger Centre',
  phone: '+213 21 63 42 10',
};

export const doctors = [
  {
    id: 'doc-amine',
    fullName: 'Dr. Amine Benali',
    specialtyId: 'MG',
    room: 'Salle 1',
  },
  {
    id: 'doc-salma',
    fullName: 'Dr. Salma Haddad',
    specialtyId: 'CARDIO',
    room: 'Salle 2',
  },
  {
    id: 'doc-karim',
    fullName: 'Dr. Karim Mansouri',
    specialtyId: 'PED',
    room: 'Salle 3',
  },
  {
    id: 'doc-nadia',
    fullName: 'Dr. Nadia Boudiaf',
    specialtyId: 'DERM',
    room: 'Salle 4',
  },
];

const minutesAgo = (minutes) => new Date(Date.now() - minutes * 60_000).toISOString();

const dayStart = minutesAgo(100);
const dateToday = new Date().toISOString().slice(0, 10);
const yesterday = new Date(Date.now() - 86_400_000).toISOString().slice(0, 10);

export const consultationDays = [
  {
    id: 'day-today',
    date: dateToday,
    status: DAY_STATUS.OUVERTE,
    openedAt: dayStart,
    closedAt: null,
    openedBy: 'usr-secretary',
    label: 'Journée en cours',
  },
  {
    id: 'day-yesterday',
    date: yesterday,
    status: DAY_STATUS.FERMEE,
    openedAt: new Date(Date.now() - 86_400_000 - 6_000_000).toISOString(),
    closedAt: new Date(Date.now() - 86_400_000 - 120_000).toISOString(),
    openedBy: 'usr-secretary',
    label: 'Journée précédente',
  },
];

export const patients = [
  { id: 'pat-yasmine', fullName: 'Yasmine Bouzid', phone: '+213 555 41 28 90' },
  { id: 'pat-omar', fullName: 'Omar Khelifi', phone: '+213 661 82 14 05' },
  { id: 'pat-lina', fullName: 'Lina Meziane', phone: '+213 773 90 55 12' },
  { id: 'pat-rafik', fullName: 'Rafik Belkacem', phone: '+213 550 33 47 61' },
  { id: 'pat-sonia', fullName: 'Sonia Berrada', phone: '+213 664 19 73 44' },
  { id: 'pat-adel', fullName: 'Adel Zerrouki', phone: '+213 555 08 62 17' },
  { id: 'pat-nour', fullName: 'Nour El Houda Saidi', phone: '+213 772 26 81 03' },
  { id: 'pat-farid', fullName: 'Farid Djabri', phone: '+213 661 45 09 88' },
  { id: 'pat-imane', fullName: 'Imane Rahmani', phone: '+213 550 71 34 26' },
  { id: 'pat-tarek', fullName: 'Tarek Bensalem', phone: '+213 777 12 98 50' },
  { id: 'pat-hania', fullName: 'Hania Cherif', phone: '+213 663 54 20 19' },
  { id: 'pat-malik', fullName: 'Malik Larbi', phone: '+213 555 89 40 72' },
];

/** Demo accounts used by the isolated mock authentication adapter. */
export const users = [
  {
    id: 'usr-patient',
    fullName: 'Yasmine Bouzid',
    email: 'patient@medqueue.dz',
    password: 'patient123',
    role: ROLES.PATIENT,
    patientId: 'pat-yasmine',
  },
  {
    id: 'usr-secretary',
    fullName: 'Meriem Cherif',
    email: 'secretariat@medqueue.dz',
    password: 'secretariat123',
    role: ROLES.SECRETARY,
  },
  {
    id: 'usr-doctor',
    fullName: 'Dr. Amine Benali',
    email: 'docteur@medqueue.dz',
    password: 'docteur123',
    role: ROLES.DOCTOR,
    doctorId: 'doc-amine',
  },
];

const ticket = (sequence, patientId, reasonKey, status, extra = {}) => ({
  id: `tkt-${sequence}`,
  number: `MQ-${sequence}`,
  dayId: 'day-today',
  patientId,
  doctorId: 'doc-amine',
  specialtyId: 'MG',
  reasonKey,
  status,
  createdAt: minutesAgo(extra.createdMinutesAgo ?? 95 - (sequence - 2400) * 6),
  calledAt:
    status === TICKET_STATUS.APPELE ||
    status === TICKET_STATUS.EN_CONSULTATION ||
    status === TICKET_STATUS.TERMINE
      ? minutesAgo(12)
      : null,
  consultationStartedAt:
    status === TICKET_STATUS.EN_CONSULTATION || status === TICKET_STATUS.TERMINE
      ? minutesAgo(8)
      : null,
  completedAt: status === TICKET_STATUS.TERMINE ? minutesAgo(4) : null,
  absenceMarkedAt: status === TICKET_STATUS.ABSENT ? minutesAgo(20) : null,
  delayMinutes: 0,
  isEmergency: false,
  sequence,
  ...extra,
});

export const tickets = [
  ticket(2401, 'pat-adel', 'CONTROLE', TICKET_STATUS.TERMINE, {
    createdMinutesAgo: 95,
  }),
  ticket(2402, 'pat-sonia', 'CONSULTATION', TICKET_STATUS.TERMINE, {
    createdMinutesAgo: 88,
  }),
  ticket(2403, 'pat-omar', 'CONTROLE', TICKET_STATUS.TERMINE, {
    createdMinutesAgo: 78,
  }),
  ticket(2404, 'pat-farid', 'CONSULTATION', TICKET_STATUS.ABSENT, {
    createdMinutesAgo: 72,
    absenceMarkedAt: minutesAgo(40),
  }),
  ticket(2405, 'pat-lina', 'CONSULTATION', TICKET_STATUS.EN_CONSULTATION, {
    createdMinutesAgo: 66,
  }),
  ticket(2406, 'pat-rafik', 'CONTROLE', TICKET_STATUS.APPELE, {
    createdMinutesAgo: 58,
  }),
  ticket(2407, 'pat-nour', 'URGENCE', TICKET_STATUS.EN_ATTENTE, {
    createdMinutesAgo: 22,
    isEmergency: true,
  }),
  ticket(2408, 'pat-yasmine', 'CONSULTATION', TICKET_STATUS.EN_ATTENTE, {
    createdMinutesAgo: 50,
  }),
  ticket(2409, 'pat-imane', 'CONTROLE', TICKET_STATUS.EN_ATTENTE, {
    createdMinutesAgo: 44,
    delayMinutes: 5,
  }),
  ticket(2410, 'pat-tarek', 'CONSULTATION', TICKET_STATUS.EN_ATTENTE, {
    createdMinutesAgo: 38,
  }),
  ticket(2411, 'pat-hania', 'CONTROLE', TICKET_STATUS.EN_ATTENTE, {
    createdMinutesAgo: 30,
  }),
  ticket(2412, 'pat-malik', 'CONSULTATION', TICKET_STATUS.EN_ATTENTE, {
    createdMinutesAgo: 18,
  }),
];
