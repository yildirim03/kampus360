/**
 * Kampüs360 — Aşama 6.1 Ortak Sayfa Kabuğu Başlatıcısı
 * Gezinme çubuğu, altbilgi, parola görünürlük düğmesi ve mobil görünüm geçişini yönetir.
 */

import { fetchSession } from "../core/auth.js";
import { mountAdminSidebar, mountFooter, mountStudentTopbar } from "../components/nav.js";

function initPasswordToggles() {
  document.querySelectorAll("[data-password-toggle]").forEach((btn) => {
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

async function bootstrap() {
  const session = await fetchSession();

  const studentNavMount = document.getElementById("student-topbar-mount");
  if (studentNavMount) {
    mountStudentTopbar(studentNavMount, session);
  }

  const adminSidebar = document.getElementById("admin-sidebar");
  if (adminSidebar) {
    const backdrop = document.getElementById("admin-sidebar-backdrop");
    const toggleBtn = document.getElementById("admin-menu-toggle");
    mountAdminSidebar(adminSidebar, backdrop, toggleBtn);
    const adminUserEl = document.getElementById("admin-user-label");
    if (adminUserEl && session.authenticated && session.user) {
      adminUserEl.textContent = session.user.full_name || session.user.email;
    }
  }

  const footerMount = document.getElementById("site-footer-mount");
  if (footerMount) {
    mountFooter(footerMount);
  }

  initPasswordToggles();
  initMobileMapSwitch();
}

bootstrap();
