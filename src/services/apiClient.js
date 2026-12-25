import axios from 'axios';
import { normalizeError } from '../utils/errors.js';
import { getAuthToken } from './tokenStorage.js';

const COLD_START_THRESHOLD = Number(import.meta.env.VITE_COLD_START_THRESHOLD_MS ?? 3000);

const coldStartListeners = new Set();

/**
 * Subscribe to slow-backend (Render free-tier cold start) notifications.
 * Returns an unsubscribe function.
 */
export function onSlowRequest(listener) {
  coldStartListeners.add(listener);
  return () => coldStartListeners.delete(listener);
}

function broadcastSlowRequest(isWaiting) {
  coldStartListeners.forEach((listener) => listener(isWaiting));
}

export const apiClient = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || '/api',
  timeout: 45_000,
  headers: { 'Content-Type': 'application/json' },
});

let pendingRequests = 0;

apiClient.interceptors.request.use((config) => {
  const token = getAuthToken();
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  pendingRequests += 1;
  const threshold = Number.isFinite(COLD_START_THRESHOLD) ? COLD_START_THRESHOLD : 3000;
  config._coldStartTimer = setTimeout(() => {
    if (pendingRequests > 0) broadcastSlowRequest(true);
  }, threshold);
  return config;
});

function finishRequest(config) {
  if (config?._coldStartTimer) {
    clearTimeout(config._coldStartTimer);
    config._coldStartTimer = null;
    pendingRequests = Math.max(0, pendingRequests - 1);
  }
  if (pendingRequests === 0) {
    broadcastSlowRequest(false);
  }
}

apiClient.interceptors.response.use(
  (response) => {
    finishRequest(response.config);
    return response;
  },
  (error) => {
    finishRequest(error.config);
    return Promise.reject(normalizeError(error));
  },
);

export function isMockMode() {
  return import.meta.env.VITE_USE_MOCK_API !== 'false';
}
