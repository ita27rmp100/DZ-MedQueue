import { create } from 'zustand';
import {
  closeConsultationDay,
  createConsultationDay,
  createTicket,
  getBootstrap,
  getTickets,
  openConsultationDay,
  resetDemo,
  setTicketDelay,
  transitionTicket,
} from '../services/clinicService.js';
import { computeDayStats } from '../utils/queueStats.js';
import { useAuthStore } from './authStore.js';

/**
 * Global clinic data store. Every action delegates to clinicService; no
 * component talks to Axios or the mock backend directly. Authoritative state
 * is always the response of the service layer.
 */
export const useClinicStore = create((set, get) => {
  const token = () => useAuthStore.getState().accessToken;

  return {
    clinic: null,
    specialties: [],
    doctors: [],
    patients: [],
    days: [],
    activeDayId: null,
    tickets: [],
    stats: computeDayStats([]),
    loading: false,
    initialized: false,
    error: null,
    lastSyncedAt: null,

    /** Initial full load (reference data + days + tickets). */
    bootstrap: async () => {
      set({ loading: true, error: null });
      try {
        const data = await getBootstrap(token());
        set({
          ...data,
          stats: computeDayStats(data.tickets, data.activeDayId),
          loading: false,
          initialized: true,
          lastSyncedAt: Date.now(),
        });
        return data;
      } catch (error) {
        set({ loading: false, error, initialized: true });
        throw error;
      }
    },

    /** Silent refresh used by the live-update hook and manual refresh. */
    refresh: async ({ silent = false } = {}) => {
      if (!silent) set({ loading: true });
      try {
        const data = await getBootstrap(token());
        set({
          ...data,
          stats: computeDayStats(data.tickets, data.activeDayId),
          loading: false,
          error: null,
          lastSyncedAt: Date.now(),
        });
      } catch (error) {
        set({ loading: false, error });
        throw error;
      }
    },

    /**
     * Lightweight queue poll used by the live dashboard. Reuses the existing
     * getTickets() service (no duplicated API requests) and only updates
     * ticket/queue data so reference data stays stable.
     */
    refreshTickets: async ({ silent = true } = {}) => {
      if (!silent) set({ loading: true, error: null });
      try {
        const data = await getTickets(token(), {});
        set((state) => {
          const tickets = data.tickets ?? state.tickets;
          return {
            tickets,
            stats: data.stats ?? computeDayStats(tickets, state.activeDayId),
            loading: false,
            error: silent ? state.error : null,
            lastSyncedAt: Date.now(),
          };
        });
        return data;
      } catch (error) {
        if (!silent) set({ loading: false, error });
        // Silent polling failures keep existing queue data visible.
        throw error;
      }
    },

    createDay: async (payload) => {
      const { day } = await createConsultationDay(token(), payload);
      set((state) => ({
        days: [day, ...state.days],
      }));
      return day;
    },

    setActiveDay: (dayId) =>
      set((state) => ({
        activeDayId: dayId,
        stats: computeDayStats(state.tickets, dayId),
      })),

    openDay: async (dayId) => {
      const { day } = await openConsultationDay(token(), dayId);
      set((state) => ({
        days: state.days.map((candidate) => (candidate.id === day.id ? day : candidate)),
        activeDayId: day.id,
      }));
      return day;
    },

    closeDay: async (dayId) => {
      const { day } = await closeConsultationDay(token(), dayId);
      set((state) => ({
        days: state.days.map((candidate) => (candidate.id === day.id ? day : candidate)),
        activeDayId:
          state.activeDayId === day.id
            ? (state.days.find((c) => c.id !== day.id)?.id ?? null)
            : state.activeDayId,
      }));
      return day;
    },

    createTicket: async (payload) => {
      const { ticket, tickets } = await createTicket(token(), payload);
      set((state) => ({
        tickets,
        stats: computeDayStats(tickets, state.activeDayId),
      }));
      return ticket;
    },

    transitionTicket: async (ticketId, targetStatus) => {
      const { ticket, tickets } = await transitionTicket(token(), ticketId, targetStatus);
      set((state) => ({
        tickets,
        stats: computeDayStats(tickets, state.activeDayId),
      }));
      return ticket;
    },

    setTicketDelay: async (ticketId, delayMinutes) => {
      const { tickets } = await setTicketDelay(token(), ticketId, delayMinutes);
      set((state) => ({
        tickets,
        stats: computeDayStats(tickets, state.activeDayId),
      }));
    },

    resetDemo: async () => {
      await resetDemo(token());
      await get().bootstrap();
    },
  };
});
