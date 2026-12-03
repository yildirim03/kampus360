/**
 * Kampüs360 — Oturum Durumu Yardımcıları (/api/auth/me)
 */

import { apiRequest, clearCsrfToken, setCsrfToken } from "./api.js";

let currentSession = { authenticated: false, user: null };

export async function fetchSession() {
  try {
    const data = await apiRequest("/api/auth/me");
    if (data && data.authenticated && data.user) {
      currentSession = { authenticated: true, user: data.user };
      if (data.csrf_token) {
        setCsrfToken(data.csrf_token);
      }
    } else {
      currentSession = { authenticated: false, user: null };
      clearCsrfToken();
    }
  } catch {
    currentSession = { authenticated: false, user: null };
    clearCsrfToken();
  }
  return currentSession;
}

export function getCachedSession() {
  return currentSession;
}
