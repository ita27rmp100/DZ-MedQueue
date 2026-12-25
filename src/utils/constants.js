/**
 * Domain constants shared by the UI, the state machine, the mock backend
 * and the future FastAPI service layer.
 */

export const ROLES = {
  PATIENT: 'PATIENT',
  SECRETARY: 'SECRETARY',
  DOCTOR: 'DOCTOR',
};

export const ROLE_HOME = {
  [ROLES.PATIENT]: '/patient',
  [ROLES.SECRETARY]: '/secretary',
  [ROLES.DOCTOR]: '/doctor',
};

export const TICKET_STATUS = {
  EN_ATTENTE: 'EN_ATTENTE',
  APPELE: 'APPELE',
  EN_CONSULTATION: 'EN_CONSULTATION',
  TERMINE: 'TERMINE',
  ABSENT: 'ABSENT',
};

export const DAY_STATUS = {
  PLANIFIEE: 'PLANIFIEE',
  OUVERTE: 'OUVERTE',
  FERMEE: 'FERMEE',
};

/**
 * Standard consultation reasons from the project specification:
 * - Contrôle = 10 minutes
 * - Consultation = 20 minutes
 * - Urgence = priority at the head of the queue
 *
 * `priority: true` means the ticket is inserted ahead of non-urgent waiting
 * tickets. The displayed 10-minute duration is an explicit frontend demo
 * assumption; the backend remains authoritative for final estimates.
 */
export const REASONS = {
  CONTROLE: {
    key: 'CONTROLE',
    labelKey: 'reasons.controle',
    durationMinutes: 10,
    priority: false,
  },
  CONSULTATION: {
    key: 'CONSULTATION',
    labelKey: 'reasons.consultation',
    durationMinutes: 20,
    priority: false,
  },
  URGENCE: {
    key: 'URGENCE',
    labelKey: 'reasons.urgence',
    durationMinutes: 10,
    priority: true,
  },
};

export const REASON_LIST = Object.values(REASONS);

export const LANGUAGES = {
  fr: { code: 'fr', label: 'Français', dir: 'ltr', locale: 'fr-DZ' },
  ar: { code: 'ar', label: 'العربية', dir: 'rtl', locale: 'ar-DZ' },
};

export const STORAGE_KEYS = {
  AUTH: 'dz_medqueue_auth',
  LANGUAGE: 'dz_medqueue_lang',
};
