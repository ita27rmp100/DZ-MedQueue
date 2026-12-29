import { apiClient, isMockMode } from './apiClient.js';
import { getAuthToken } from './tokenStorage.js';
import { mockAuth } from '../mocks/mockBackend.js';

/**
 * Authentication service boundary.
 * Future FastAPI endpoints:
 *   POST /auth/login     -> { access_token, token_type, user }
 *   POST /auth/register  -> { access_token, token_type, user }
 *   GET  /auth/me        -> { user }
 *
 * All callers consume the same normalized shape: { accessToken, user }.
 */
export async function login(credentials) {
  if (isMockMode()) {
    return mockAuth.login(credentials);
  }
  const { data } = await apiClient.post('/auth/login', credentials);
  return {
    accessToken: data.access_token ?? data.accessToken,
    tokenType: data.token_type ?? 'bearer',
    user: data.user,
  };
}

export async function register(payload) {
  if (isMockMode()) {
    return mockAuth.register(payload);
  }
  const { data } = await apiClient.post('/auth/register', payload);
  return {
    accessToken: data.access_token ?? data.accessToken,
    tokenType: data.token_type ?? 'bearer',
    user: data.user,
  };
}

export async function getCurrentUser() {
  if (isMockMode()) {
    const session = await mockAuth.me(getAuthToken());
    return session.user;
  }
  const { data } = await apiClient.get('/auth/me');
  return data.user;
}
