import test from 'node:test';
import assert from 'node:assert/strict';
import {
  canTransition,
  getAllowedNextStates,
  isTerminalStatus,
  assertTransition,
} from './ticketStateMachine.js';
import { ApiError } from './errors.js';
import { TICKET_STATUS as S } from './constants.js';

test('a waiting ticket can be called or marked absent', () => {
  assert.deepEqual(getAllowedNextStates(S.EN_ATTENTE), [S.APPELE, S.ABSENT]);
  assert.equal(canTransition(S.EN_ATTENTE, S.APPELE), true);
  assert.equal(canTransition(S.EN_ATTENTE, S.ABSENT), true);
});

test('an illegal jump from waiting to consultation is rejected', () => {
  assert.equal(canTransition(S.EN_ATTENTE, S.EN_CONSULTATION), false);
  assert.throws(
    () => assertTransition(S.EN_ATTENTE, S.EN_CONSULTATION),
    (error) => error instanceof ApiError && error.status === 409,
  );
});

test('called ticket may start consultation or become absent', () => {
  assert.deepEqual(getAllowedNextStates(S.APPELE), [S.EN_CONSULTATION, S.ABSENT]);
});

test('consultation can only move to TERMINE', () => {
  assert.deepEqual(getAllowedNextStates(S.EN_CONSULTATION), [S.TERMINE]);
  assert.equal(canTransition(S.EN_CONSULTATION, S.ABSENT), false);
});

test('TERMINE and ABSENT are terminal states', () => {
  assert.equal(isTerminalStatus(S.TERMINE), true);
  assert.equal(isTerminalStatus(S.ABSENT), true);
  assert.equal(canTransition(S.ABSENT, S.EN_ATTENTE), false);
  assert.equal(assertTransition(S.EN_CONSULTATION, S.TERMINE), S.TERMINE);
});
