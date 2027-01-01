import test from 'node:test';
import assert from 'node:assert/strict';
import { ApiError, normalizeError, errorToTranslationKey } from './errors.js';

function axiosError(status, detail) {
  return { response: { status, data: { detail } } };
}

test('maps known 409 conflict codes to dedicated translation keys', () => {
  const cases = [
    ['DAY_NOT_OPEN', 'errors.dayNotOpen'],
    ['TICKET_ALREADY_ACTIVE', 'errors.ticketAlreadyActive'],
    ['CONSULTATION_IN_PROGRESS', 'errors.consultationInProgress'],
    ['DAY_HAS_CONSULTATION_IN_PROGRESS', 'errors.dayHasConsultationInProgress'],
    ['TICKET_NOT_DELAYABLE', 'errors.ticketNotDelayable'],
    ['EMAIL_ALREADY_EXISTS', 'errors.emailAlreadyExists'],
  ];

  for (const [detail, key] of cases) {
    const err = normalizeError(axiosError(409, detail));
    assert.equal(err instanceof ApiError, true);
    assert.equal(err.status, 409);
    assert.equal(err.code, detail);
    assert.equal(errorToTranslationKey(err), key);
  }
});

test('maps transition conflict details to transition message', () => {
  const err = normalizeError(
    axiosError(409, 'Invalid ticket state transition: EN_ATTENTE -> TERMINE'),
  );
  assert.equal(err.code, 'TICKET_TRANSITION_INVALID');
  assert.equal(errorToTranslationKey(err), 'errors.transition');
});

test('keeps unknown 409 conflicts generic and preserves existing status mappings', () => {
  const conflict = normalizeError(axiosError(409, 'SOMETHING_ELSE'));
  assert.equal(conflict.code, 'CONFLICT');
  assert.equal(errorToTranslationKey(conflict), 'errors.conflict');

  assert.equal(normalizeError(axiosError(401, 'x')).code, 'UNAUTHORIZED');
  assert.equal(normalizeError(axiosError(403, 'x')).code, 'FORBIDDEN');
  assert.equal(normalizeError(axiosError(404, 'x')).code, 'NOT_FOUND');
  assert.equal(normalizeError(axiosError(422, 'x')).code, 'VALIDATION_ERROR');
});

test('preserves network and timeout handling', () => {
  assert.equal(normalizeError({ code: 'ECONNABORTED' }).code, 'COLD_START');
  assert.equal(normalizeError(new Error('offline')).code, 'NETWORK_ERROR');
});
