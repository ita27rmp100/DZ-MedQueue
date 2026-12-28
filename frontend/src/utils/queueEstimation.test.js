import test from 'node:test';
import assert from 'node:assert/strict';
import {
  estimateQueue,
  getOrderedWaitingQueue,
  getNextTicketNumber,
} from './queueEstimation.js';
import { TICKET_STATUS as S } from './constants.js';

const NOW = new Date('2026-12-25T09:00:00.000Z').getTime();

function makeTicket(id, reasonKey, extra = {}) {
  return {
    id,
    number: id,
    reasonKey,
    status: S.EN_ATTENTE,
    createdAt: new Date(NOW - 600_000).toISOString(),
    sequence: Number(id),
    ...extra,
  };
}

test('standard durations are 10 min for Contrôle and 20 min for Consultation', () => {
  const result = estimateQueue(
    [makeTicket('MQ-2401', 'CONTROLE'), makeTicket('MQ-2402', 'CONSULTATION')],
    { now: NOW },
  );
  assert.equal(result[0].estimatedWaitMinutes, 10);
  assert.equal(result[1].estimatedWaitMinutes, 30);
  assert.equal(result[1].patientsAhead, 1);
});

test('Urgence tickets are placed at the head of the waiting queue', () => {
  const result = getOrderedWaitingQueue([
    makeTicket('MQ-2401', 'CONSULTATION'),
    makeTicket('MQ-2402', 'URGENCE'),
  ]);
  assert.equal(result[0].number, 'MQ-2402');
  assert.equal(result[0].patientsAhead, 0);
  assert.equal(result[1].patientsAhead, 1);
});

test('marking an earlier patient absent recalculates downstream estimates', () => {
  const tickets = [
    makeTicket('MQ-2401', 'CONSULTATION', { status: S.ABSENT }),
    makeTicket('MQ-2402', 'CONTROLE'),
  ];
  const result = estimateQueue(tickets, { now: NOW });
  assert.equal(result[1].estimatedWaitMinutes, 10);
  assert.equal(result[1].patientsAhead, 0);
});

test('a delay cascades to every subsequent patient', () => {
  const tickets = [
    makeTicket('MQ-2401', 'CONTROLE', { delayMinutes: 15 }),
    makeTicket('MQ-2402', 'CONTROLE'),
  ];
  const result = estimateQueue(tickets, { now: NOW });
  assert.equal(result[0].estimatedWaitMinutes, 25);
  assert.equal(result[1].estimatedWaitMinutes, 35);
});

test('terminal and in-consultation tickets receive appropriate estimates', () => {
  const result = estimateQueue(
    [
      makeTicket('MQ-2401', 'CONSULTATION', { status: S.EN_CONSULTATION }),
      makeTicket('MQ-2402', 'CONTROLE', { status: S.TERMINE }),
    ],
    { now: NOW },
  );
  assert.equal(result[0].estimatedWaitMinutes, 0);
  assert.equal(result[1].estimatedAt, null);
});

test('next ticket number increments above the highest existing number', () => {
  assert.equal(getNextTicketNumber([{ number: 'MQ-2401' }, { number: 'MQ-2409' }]), 'MQ-2410');
});
