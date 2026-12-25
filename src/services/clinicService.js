import { apiClient, isMockMode } from './apiClient.js';
import { mockClinic, mockQueue } from '../mocks/mockBackend.js';

/**
 * Data service boundary for the clinic domain.
 *
 * Future FastAPI endpoints (to be implemented by the backend team):
 *   GET   /bootstrap                       -> clinic, doctors, specialties, days, tickets
 *   GET   /consultation-days
 *   POST  /consultation-days               -> create a planned day
 *   POST  /consultation-days/{id}/open     -> open the session
 *   POST  /consultation-days/{id}/close    -> close the session
 *   GET   /tickets?day_id=&status=&search= -> { tickets, stats, server_time }
 *   POST  /tickets                         -> create a ticket (or emergency)
 *   PATCH /tickets/{id}/status             -> strict state transition
 *
 * Components never call Axios or the mock backend directly: they call these
 * functions through the Zustand store.
 */

export function getBootstrap(token) {
  if (isMockMode()) return mockClinic.getBootstrap(token);
  return apiClient.get('/bootstrap').then(({ data }) => ({
    clinic: data.clinic,
    specialties: data.specialties,
    doctors: data.doctors,
    patients: data.patients ?? [],
    days: data.days,
    activeDayId: data.active_day_id ?? data.activeDayId,
    tickets: data.tickets,
    serverTime: data.server_time ?? data.serverTime,
  }));
}

export function createConsultationDay(token, payload) {
  if (isMockMode()) return mockClinic.createDay(token, payload);
  return apiClient
    .post('/consultation-days', { date: payload.date })
    .then(({ data }) => ({ day: data }));
}

export function openConsultationDay(token, dayId) {
  if (isMockMode()) return mockClinic.openDay(token, dayId);
  return apiClient.post(`/consultation-days/${dayId}/open`).then(({ data }) => ({ day: data }));
}

export function closeConsultationDay(token, dayId) {
  if (isMockMode()) return mockClinic.closeDay(token, dayId);
  return apiClient
    .post(`/consultation-days/${dayId}/close`)
    .then(({ data }) => ({ day: data }));
}

export function getTickets(token, filters = {}) {
  if (isMockMode()) return mockQueue.listTickets(token, filters);
  return apiClient.get('/tickets', { params: filters }).then(({ data }) => ({
    tickets: data.items ?? data.tickets,
    stats: data.stats,
    serverTime: data.server_time ?? data.serverTime,
  }));
}

export function createTicket(token, payload) {
  if (isMockMode()) return mockQueue.createTicket(token, payload);
  return apiClient.post('/tickets', payload).then(({ data }) => ({
    ticket: data.ticket ?? data,
    tickets: data.tickets,
  }));
}

export function transitionTicket(token, ticketId, targetStatus) {
  if (isMockMode()) return mockQueue.transitionTicket(token, ticketId, targetStatus);
  return apiClient
    .patch(`/tickets/${ticketId}/status`, { status: targetStatus })
    .then(({ data }) => ({
      ticket: data.ticket ?? data,
      tickets: data.tickets,
    }));
}

export function setTicketDelay(token, ticketId, delayMinutes) {
  if (isMockMode()) return mockQueue.setDelay(token, ticketId, delayMinutes);
  return apiClient
    .patch(`/tickets/${ticketId}/delay`, { delay_minutes: delayMinutes })
    .then(({ data }) => ({
      ticket: data.ticket ?? data,
      tickets: data.tickets,
    }));
}

export function resetDemo(token) {
  if (isMockMode()) return mockQueue.resetDemo(token);
  throw new Error('resetDemo is only available in mock mode');
}
