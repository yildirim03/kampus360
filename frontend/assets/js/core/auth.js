/**
 * Kampüs360 — Kimlik Doğrulama, Oturum Yönetimi, CSRF Çıkış ve Open-Redirect Koruması
 * Hassas oturum veya parola bilgisi asla localStorage/sessionStorage içine yazılmaz.
 */

import { ApiError, apiRequest, clearCsrfToken, setCsrfToken } from "./api.js";
import { ROUTES } from "./constants.js";

const STUDENT_ALLOWED_NEXT = new Set([ROUTES.map, ROUTES.myIssues]);
const ADMIN_ALLOWED_NEXT = new Set([
  ROUTES.adminDashboard,
  ROUTES.adminIssues,
  ROUTES.adminAnalysis,
  ROUTES.adminPriority,
  ROUTES.map,
  ROUTES.myIssues,
]);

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
      currentSession = {
        authenticated: false,
        user: null,
        session_expired: Boolean(data && data.session_expired),
      };
      clearCsrfToken();
    }
  } catch {
    currentSession = { authenticated: false, user: null, session_expired: false };
    clearCsrfToken();
  }
  return currentSession;
}

export function getCachedSession() {
  return currentSession;
}

export async function loginUser({ email, password }) {
  const data = await apiRequest("/api/auth/login", {
    method: "POST",
    body: { email, password },
  });
  currentSession = { authenticated: true, user: data.user };
  return data;
}

export async function registerUser({ full_name, email, password }) {
  const data = await apiRequest("/api/auth/register", {
    method: "POST",
    body: { full_name, email, password },
  });
  currentSession = { authenticated: true, user: data.user };
  return data;
}

export async function logoutUser() {
  try {
    await apiRequest("/api/auth/logout", { method: "POST" });
  } catch (err) {
    if (err instanceof ApiError && err.status === 401) {
      currentSession = { authenticated: false, user: null };
      clearCsrfToken();
      return { expired: true };
    }
    throw err;
  }
  currentSession = { authenticated: false, user: null };
  clearCsrfToken();
  return { expired: false };
}

/**
 * Open redirect açığına karşı yalnızca uygulamanın izinli yerel yollarına yönlendirir.
 */
export function resolveSafeNextUrl(role, rawNext) {
  const defaultTarget = role === "admin" ? ROUTES.adminDashboard : ROUTES.map;
  if (typeof rawNext !== "string") {
    return defaultTarget;
  }

  const trimmed = rawNext.trim();
  // Yalnızca tek '/' ile başlayan, protokol/çift eğik çizgi/ters eğik çizgi içermeyen yollar
  if (
    !trimmed.startsWith("/") ||
    trimmed.startsWith("//") ||
    trimmed.includes("\\") ||
    trimmed.includes("://") ||
    trimmed.includes("\r") ||
    trimmed.includes("\n")
  ) {
    return defaultTarget;
  }

  const cleanPath = trimmed.split("?")[0].split("#")[0].replace(/\/+$/, "") || "/";
  const allowedSet = role === "admin" ? ADMIN_ALLOWED_NEXT : STUDENT_ALLOWED_NEXT;
  return allowedSet.has(cleanPath) ? cleanPath : defaultTarget;
}

export function buildLoginRedirectUrl(reason = "oturum_bitti") {
  const currentPath = window.location.pathname || ROUTES.map;
  const params = new URLSearchParams();
  if (reason) params.set("durum", reason);
  if (STUDENT_ALLOWED_NEXT.has(currentPath) || ADMIN_ALLOWED_NEXT.has(currentPath)) {
    params.set("next", currentPath);
  }
  return `${ROUTES.login}?${params.toString()}`;
}
