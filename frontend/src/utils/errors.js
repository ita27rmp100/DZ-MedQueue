/**
 * Centralized error representation used by both the Axios layer and the
 * in-memory mock adapter so components never inspect raw Axios errors.
 */
export class ApiError extends Error {
  constructor(status, code, details = null, retryAfterMs = null) {
    super(code);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
    this.details = details;
    this.retryAfterMs = retryAfterMs;
  }
}

export const ERROR_MESSAGES = {
  NETWORK_ERROR: 'errors.network',
  COLD_START: 'errors.coldStart',
  BAD_REQUEST: 'errors.badRequest',
  UNAUTHORIZED: 'errors.unauthorized',
  FORBIDDEN: 'errors.forbidden',
  NOT_FOUND: 'errors.notFound',
  CONFLICT: 'errors.conflict',
  VALIDATION_ERROR: 'errors.validation',
  SERVER_ERROR: 'errors.server',
  TICKET_TRANSITION_INVALID: 'errors.transition',
  DAY_NOT_OPEN: 'errors.dayNotOpen',
  TICKET_ALREADY_ACTIVE: 'errors.ticketAlreadyActive',
  CONSULTATION_IN_PROGRESS: 'errors.consultationInProgress',
  DAY_HAS_CONSULTATION_IN_PROGRESS: 'errors.dayHasConsultationInProgress',
  TICKET_NOT_DELAYABLE: 'errors.ticketNotDelayable',
  EMAIL_ALREADY_EXISTS: 'errors.emailAlreadyExists',
};

const CONFLICT_CODES = new Set([
  'DAY_NOT_OPEN',
  'TICKET_ALREADY_ACTIVE',
  'CONSULTATION_IN_PROGRESS',
  'DAY_HAS_CONSULTATION_IN_PROGRESS',
  'TICKET_NOT_DELAYABLE',
  'EMAIL_ALREADY_EXISTS',
]);

function mapConflictDetail(detail) {
  if (typeof detail !== 'string') return null;
  const normalized = detail.trim().toUpperCase();
  if (CONFLICT_CODES.has(normalized)) return normalized;
  if (normalized.includes('TRANSITION')) return 'TICKET_TRANSITION_INVALID';
  return null;
}

export function errorToTranslationKey(error) {
  if (error instanceof ApiError) {
    return ERROR_MESSAGES[error.code] ?? ERROR_MESSAGES.SERVER_ERROR;
  }
  return ERROR_MESSAGES.NETWORK_ERROR;
}

/**
 * Converts an Axios error (or any unknown thrown value) into an ApiError.
 * @param {unknown} error
 * @returns {ApiError}
 */
export function normalizeError(error) {
  if (error instanceof ApiError) return error;

  if (error?.code === 'ECONNABORTED' || error?.code === 'ETIMEDOUT') {
    return new ApiError(503, 'COLD_START');
  }
  if (!error?.response) {
    return new ApiError(0, 'NETWORK_ERROR');
  }

  const { status, data } = error.response;
  const codeByStatus = {
    400: 'BAD_REQUEST',
    401: 'UNAUTHORIZED',
    403: 'FORBIDDEN',
    404: 'NOT_FOUND',
    409: 'CONFLICT',
    422: 'VALIDATION_ERROR',
  };

  const detail = typeof data?.detail === 'string' ? data.detail : (data?.detail ?? null);
  let code = codeByStatus[status] ?? 'SERVER_ERROR';
  if (status === 409) {
    code = mapConflictDetail(detail) ?? 'CONFLICT';
  } else if (typeof detail === 'string' && detail.toLowerCase().includes('transition')) {
    code = 'TICKET_TRANSITION_INVALID';
  }

  return new ApiError(status, code, detail);
}
