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

function enforceClientSessionGuard(session) {
  const path = window.location.pathname.replace(/\/+$/, "") || "/";
  const isAdminRoute = path === ROUTES.adminDashboard || path.startsWith(`${ROUTES.adminDashboard}/`);
  const isProtectedRoute = path === ROUTES.myIssues || isAdminRoute;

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
