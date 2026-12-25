import {
  CalendarDays,
  LayoutDashboard,
  ListOrdered,
  QrCode,
  Stethoscope,
  Ticket,
} from 'lucide-react';
import { ROLES } from '../utils/constants.js';

/** Single source of truth for navigation, role permissions and page titles. */
export const NAV_BY_ROLE = {
  [ROLES.PATIENT]: [
    { to: '/patient', labelKey: 'nav.patientDashboard', Icon: LayoutDashboard, end: true },
    { to: '/patient/tickets/new', labelKey: 'nav.takeTicket', Icon: Ticket },
    { to: '/patient/ticket', labelKey: 'nav.myTicket', Icon: QrCode },
  ],
  [ROLES.SECRETARY]: [
    { to: '/secretary', labelKey: 'nav.secretaryDashboard', Icon: LayoutDashboard, end: true },
    { to: '/secretary/days', labelKey: 'nav.days', Icon: CalendarDays },
    { to: '/secretary/queue', labelKey: 'nav.queue', Icon: ListOrdered },
  ],
  [ROLES.DOCTOR]: [
    { to: '/doctor', labelKey: 'nav.doctorDashboard', Icon: LayoutDashboard, end: true },
    { to: '/doctor/consultations', labelKey: 'nav.consultations', Icon: Stethoscope },
  ],
};

export const ROLE_LABEL_KEY = {
  [ROLES.PATIENT]: 'nav.rolePatient',
  [ROLES.SECRETARY]: 'nav.roleSecretary',
  [ROLES.DOCTOR]: 'nav.roleDoctor',
};

export const PAGE_TITLE_BY_PATH = [
  { match: /^\/patient\/tickets\/new/, labelKey: 'nav.takeTicket' },
  { match: /^\/patient\/ticket/, labelKey: 'nav.myTicket' },
  { match: /^\/patient/, labelKey: 'nav.patientDashboard' },
  { match: /^\/secretary\/days/, labelKey: 'nav.days' },
  { match: /^\/secretary\/queue/, labelKey: 'nav.queue' },
  { match: /^\/secretary/, labelKey: 'nav.secretaryDashboard' },
  { match: /^\/doctor\/consultations/, labelKey: 'nav.consultations' },
  { match: /^\/doctor/, labelKey: 'nav.doctorDashboard' },
];

export function getPageTitleKey(pathname) {
  return (
    PAGE_TITLE_BY_PATH.find((entry) => entry.match.test(pathname))?.labelKey ?? 'common.appName'
  );
}
