/**
 * Kampüs360 — Ortak Sayfa Kabuğu Başlatıcısı
 * Rol bazlı gezinme çubuğu, yönetici menüsü, oturum kontrolü, altbilgi,
 * parola görünürlük düğmesi ve mobil görünüm geçişini yönetir.
 */

import { buildLoginRedirectUrl, fetchSession } from "../core/auth.js";
import { ROUTES } from "../core/constants.js";
import { mountAdminSidebar, mountFooter, mountStudentTopbar } from "../components/nav.js";
import { createIcon, el } from "../components/ui.js";

let shellInitPromise = null;

function initPasswordToggles() {
  document.querySelectorAll("[data-password-toggle]").forEach((btn) => {
    if (btn.dataset.toggleBound === "true") return;
    btn.dataset.toggleBound = "true";

    const targetId = btn.getAttribute("data-password-toggle");
    const input = targetId ? document.getElementById(targetId) : null;
    if (!input) return;

    btn.addEventListener("click", () => {
      const showing = input.type === "text";
      input.type = showing ? "password" : "text";
      btn.setAttribute("aria-pressed", String(!showing));
      btn.setAttribute("aria-label", showing ? "Parolayı göster" : "Parolayı gizle");
      const useEl = btn.querySelector("use");
      if (useEl) {
        useEl.setAttribute("href", `/assets/icons/sprite.svg#icon-${showing ? "eye" : "eye-off"}`);
      }
    });
  });
}

function initMobileMapSwitch() {
  const workspace = document.querySelector("[data-mobile-view]");
  if (!workspace) return;
  const buttons = document.querySelectorAll("[data-switch-view]");
  buttons.forEach((btn) => {
    if (btn.dataset.switchBound === "true") return;
    btn.dataset.switchBound = "true";

    btn.addEventListener("click", () => {
      const targetView = btn.getAttribute("data-switch-view");
      if (!targetView) return;
      workspace.setAttribute("data-mobile-view", targetView);
      buttons.forEach((b) => {
        const active = b === btn;
        b.classList.toggle("btn-primary", active);
        b.classList.toggle("btn-secondary", !active);
        b.setAttribute("aria-pressed", String(active));
      });
    });
  });
}

function syncHomeHeroActions(session) {
  const actionsWrap = document.getElementById("home-hero-actions");
  if (!actionsWrap || !session || !session.authenticated || !session.user) return;

  actionsWrap.querySelectorAll("[data-guest-action]").forEach((node) => node.remove());

  if (actionsWrap.querySelector("[data-auth-action]")) return;

  const isAdmin = session.user.role === "admin";
  const secondaryAction = el(
    "a",
    {
      className: "btn btn-secondary btn-lg",
      href: isAdmin ? ROUTES.adminDashboard : ROUTES.myIssues,
      "data-auth-action": "true",
    },
    [
      createIcon(isAdmin ? "layout-dashboard" : "clipboard-list", "icon icon-sm"),
      el("span", { text: isAdmin ? "Yönetim Paneli" : "Bildirimlerim" }),
    ]
  );
  actionsWrap.appendChild(secondaryAction);
}

function isProtectedPathname(pathname) {
  const path = String(pathname || "/").replace(/\/+$/, "") || "/";
  const isAdminRoute = path === ROUTES.adminDashboard || path.startsWith(`${ROUTES.adminDashboard}/`);
  return path === ROUTES.myIssues || isAdminRoute;
}

function enforceClientSessionGuard(session) {
  const path = window.location.pathname.replace(/\/+$/, "") || "/";
  const isAdminRoute = path === ROUTES.adminDashboard || path.startsWith(`${ROUTES.adminDashboard}/`);
  const isProtectedRoute = isProtectedPathname(path);

  if (isProtectedRoute && (!session || !session.authenticated)) {
    window.location.replace(buildLoginRedirectUrl("oturum_bitti"));
    return false;
  }

  if (isAdminRoute && session.user && session.user.role !== "admin") {
    window.location.replace(ROUTES.map);
    return false;
  }

  return true;
}

function bindSessionTimeoutListeners(session) {
  if (!window.__kampus360SessionExpiredBound) {
    window.__kampus360SessionExpiredBound = true;
    window.addEventListener("kampus360:session-expired", () => {
      if (isProtectedPathname(window.location.pathname)) {
        window.location.replace(buildLoginRedirectUrl("oturum_bitti"));
      }
    });
  }

  if (
    session &&
    session.authenticated &&
    isProtectedPathname(window.location.pathname) &&
    !window.__kampus360VisibilityCheckBound
  ) {
    window.__kampus360VisibilityCheckBound = true;
    let lastCheckedAt = Date.now();
    document.addEventListener("visibilitychange", async () => {
      if (document.visibilityState !== "visible") return;
      const now = Date.now();
      if (now - lastCheckedAt < 60000) return;
      lastCheckedAt = now;
      const fresh = await fetchSession();
      if (!fresh || !fresh.authenticated) {
        window.location.replace(buildLoginRedirectUrl("oturum_bitti"));
      }
    });
  }
}

export function initShell() {
  if (shellInitPromise) {
    return shellInitPromise;
  }

  shellInitPromise = (async () => {
    const session = await fetchSession();

    if (!enforceClientSessionGuard(session)) {
      return session;
    }

    const studentNavMount = document.getElementById("student-topbar-mount");
    if (studentNavMount) {
      mountStudentTopbar(studentNavMount, session);
    }

    const adminSidebar = document.getElementById("admin-sidebar");
    if (adminSidebar) {
      const backdrop = document.getElementById("admin-sidebar-backdrop");
      const toggleBtn = document.getElementById("admin-menu-toggle");
      mountAdminSidebar(adminSidebar, backdrop, toggleBtn, session);
    }

    const footerMount = document.getElementById("site-footer-mount");
    if (footerMount) {
      mountFooter(footerMount);
    }

    syncHomeHeroActions(session);
    bindSessionTimeoutListeners(session);
    initPasswordToggles();
    initMobileMapSwitch();

    return session;
  })();

  return shellInitPromise;
}

// Doğrudan shell.js yükleyen sayfalarda kabuğu otomatik başlat
if (document.querySelector('script[src*="/pages/shell.js"]')) {
  initShell();
}
