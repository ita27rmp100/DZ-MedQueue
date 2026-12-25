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
};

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

  const code =
    typeof data?.detail === 'string' && data.detail.includes('transition')
      ? 'TICKET_TRANSITION_INVALID'
      : (codeByStatus[status] ?? 'SERVER_ERROR');

  return new ApiError(status, code, data?.detail ?? null);
}
