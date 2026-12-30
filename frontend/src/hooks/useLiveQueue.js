import { useEffect, useRef } from 'react';
import { useClinicStore } from '../store/clinicStore.js';
import { useUiStore } from '../store/uiStore.js';
import { onSlowRequest } from '../services/apiClient.js';

/**
 * Real-time update architecture.
 *
 * Today: periodic silent refresh of queue data (polling) through the existing
 * clinicService.getTickets() boundary. When FastAPI is connected, the same
 * store action can be driven by WebSockets/SSE instead of an interval.
 *
 * @param {object} options
 * @param {number} [options.intervalMs=5000] - Polling interval (Issue #27: 5s)
 * @param {boolean} [options.enabled=true] - Disable on auth pages
 */
export function useLiveQueue({ intervalMs = 5000, enabled = true } = {}) {
  const inFlightRef = useRef(false);

  useEffect(() => {
    if (!enabled) return undefined;

    let cancelled = false;

    const poll = async () => {
      if (cancelled || inFlightRef.current || document.hidden) return;
      inFlightRef.current = true;
      try {
        await useClinicStore.getState().refreshTickets({ silent: true });
      } catch {
        // Polling must never crash the dashboard or spam console errors.
        // Existing queue data remains visible; manual refresh surfaces errors.
      } finally {
        inFlightRef.current = false;
      }
    };

    // Refresh once after mount so new/changed tickets appear promptly.
    void poll();

    const intervalId = window.setInterval(() => {
      void poll();
    }, intervalMs);

    const handleVisibilityChange = () => {
      if (!document.hidden) void poll();
    };
    document.addEventListener('visibilitychange', handleVisibilityChange);

    return () => {
      cancelled = true;
      window.clearInterval(intervalId);
      document.removeEventListener('visibilitychange', handleVisibilityChange);
    };
  }, [enabled, intervalMs]);
}

/**
 * Bridges Axios slow-request detection (Render cold start) to the global UI
 * banner. Returns nothing; mounted once inside <AppShell>.
 */
export function useServerHealth() {
  useEffect(() => {
    const unsubscribe = onSlowRequest((isWaiting) => {
      useUiStore.getState().setWaitingForServer(isWaiting);
    });
    return unsubscribe;
  }, []);
}
