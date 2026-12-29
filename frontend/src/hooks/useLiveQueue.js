import { useEffect } from 'react';
import { useClinicStore } from '../store/clinicStore.js';
import { useUiStore } from '../store/uiStore.js';
import { onSlowRequest } from '../services/apiClient.js';

/**
 * Real-time update architecture.
 *
 * Today: periodic silent refresh of the clinic store (polling) against the
 * isolated mock backend. When FastAPI is connected, the same store actions
 * can be driven by WebSockets or Server-Sent Events by replacing the interval
 * with a subscription that calls `useClinicStore.getState().refresh({ silent: true })`.
 *
 * @param {object} options
 * @param {number} [options.intervalMs=6000] - Polling interval
 * @param {boolean} [options.enabled=true] - Disable on auth pages
 */
export function useLiveQueue({ intervalMs = 6000, enabled = true } = {}) {
  useEffect(() => {
    if (!enabled) return undefined;

    const refresh = () => {
      if (document.hidden) return;
      useClinicStore
        .getState()
        .refresh({ silent: true })
        .catch(() => {
          // Errors are surfaced by the service boundary and UI states; polling
          // must never crash the application or produce console errors.
        });
    };

    const intervalId = window.setInterval(refresh, intervalMs);
    return () => window.clearInterval(intervalId);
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
