import { create } from 'zustand';
import { login, register } from '../services/authService.js';
import {
  clearAuthSession,
  readAuthSession,
  writeAuthSession,
} from '../services/tokenStorage.js';

const initialSession = readAuthSession();

/**
 * Global authentication state. Credentials are persisted through the
 * tokenStorage boundary so switching to real JWT requires no component edits.
 */
export const useAuthStore = create((set) => ({
  user: initialSession?.user ?? null,
  accessToken: initialSession?.accessToken ?? null,
  isAuthenticated: Boolean(initialSession?.accessToken && initialSession?.user),

  login: async (credentials) => {
    const session = await login(credentials);
    writeAuthSession(session);
    set({
      user: session.user,
      accessToken: session.accessToken,
      isAuthenticated: true,
    });
    return session.user;
  },

  register: async (payload) => {
    const session = await register(payload);
    writeAuthSession(session);
    set({
      user: session.user,
      accessToken: session.accessToken,
      isAuthenticated: true,
    });
    return session.user;
  },

  logout: () => {
    clearAuthSession();
    set({ user: null, accessToken: null, isAuthenticated: false });
  },
}));
