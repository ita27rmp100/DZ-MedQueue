import { STORAGE_KEYS } from '../utils/constants.js';

/**
 * Isolated credential persistence. Today it stores the mock token; when the
 * FastAPI JWT backend is connected, this is the single place to switch to
 * secure HttpOnly cookies or keep localStorage + Authorization header.
 */
export function readAuthSession() {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEYS.AUTH);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

export function writeAuthSession(session) {
  window.localStorage.setItem(STORAGE_KEYS.AUTH, JSON.stringify(session));
}

export function clearAuthSession() {
  window.localStorage.removeItem(STORAGE_KEYS.AUTH);
}

export function getAuthToken() {
  return readAuthSession()?.accessToken ?? null;
}
