/**
 * Kampüs360 — Ortak Öğrenci Üst Çubuğu, Yönetici Lacivert Sol Menüsü ve Akademik Altbilgi
 */

import { ACADEMIC_DISCLAIMER, ROUTES } from "../core/constants.js";
import { createIcon, el } from "./ui.js";

function isCurrentPath(targetPath) {
  const current = window.location.pathname.replace(/\/+$/, "") || "/";
  const target = targetPath.replace(/\/+$/, "") || "/";
  return current === target;
}

export function mountStudentTopbar(mountEl, session) {
  if (!mountEl) return;
  mountEl.textContent = "";

  const header = el("header", { className: "topbar", role: "banner" });

  const brand = el("a", { className: "brand-link", href: ROUTES.home }, [
    el("span", { className: "brand-mark" }, [createIcon("map-pin", "icon icon-sm")]),
    el("span", { text: "Kampüs360" }),
  ]);

  const menuBtn = el(
    "button",
    {
      type: "button",
      className: "mobile-menu-btn",
      "aria-label": "Gezinme menüsünü aç veya kapat",
      "aria-expanded": "false",
    },
    [createIcon("menu", "icon")]
  );

  const navItems = [
    { href: ROUTES.map, label: "Kampüs Haritası", icon: "map" },
  ];
  if (session.authenticated) {
    navItems.push({ href: ROUTES.myIssues, label: "Bildirimlerim", icon: "clipboard-list" });
  }
  if (session.authenticated && session.user && session.user.role === "admin") {
    navItems.push({ href: ROUTES.adminDashboard, label: "Yönetim Paneli", icon: "shield" });
  }

  const nav = el(
    "nav",
    { className: "topbar-nav", "aria-label": "Ana gezinme" },
    navItems.map((item) =>
      el(
        "a",
        {
          className: "nav-link",
          href: item.href,
          "aria-current": isCurrentPath(item.href) ? "page" : undefined,
        },
        [createIcon(item.icon, "icon icon-sm"), el("span", { text: item.label })]
      )
    )
  );

  const actions = el("div", { className: "topbar-actions" });
  if (session.authenticated && session.user) {
    actions.appendChild(
      el("a", { className: "btn btn-primary btn-sm", href: `${ROUTES.map}#bildir` }, [
        createIcon("plus", "icon icon-sm"),
        el("span", { text: "Sorun Bildir" }),
      ])
    );
    actions.appendChild(
      el("span", {
        className: "text-sm text-muted",
        text: session.user.full_name || session.user.email,
      })
    );
  } else {
    actions.appendChild(
      el(
        "a",
        {
          className: "btn btn-secondary btn-sm",
          href: ROUTES.login,
          "aria-current": isCurrentPath(ROUTES.login) ? "page" : undefined,
        },
        [createIcon("log-in", "icon icon-sm"), el("span", { text: "Giriş" })]
      )
    );
    actions.appendChild(
      el(
        "a",
        {
          className: "btn btn-primary btn-sm",
          href: ROUTES.register,
          "aria-current": isCurrentPath(ROUTES.register) ? "page" : undefined,
        },
        [createIcon("user-plus", "icon icon-sm"), el("span", { text: "Kayıt Ol" })]
      )
    );
  }

  menuBtn.addEventListener("click", () => {
    const isOpen = header.classList.toggle("is-menu-open");
    menuBtn.setAttribute("aria-expanded", String(isOpen));
  });

  document.addEventListener("keydown", (evt) => {
    if (evt.key === "Escape" && header.classList.contains("is-menu-open")) {
      header.classList.remove("is-menu-open");
      menuBtn.setAttribute("aria-expanded", "false");
      menuBtn.focus();
    }
  });

  header.append(brand, menuBtn, nav, actions);
  mountEl.appendChild(header);
}

export function mountAdminSidebar(sidebarEl, backdropEl, toggleBtn) {
  if (!sidebarEl) return;
  sidebarEl.textContent = "";

  const brand = el("a", { className: "admin-sidebar-brand", href: ROUTES.adminDashboard }, [
    createIcon("shield", "icon"),
    el("span", { text: "Kampüs360 Yönetim" }),
  ]);

  const links = [
    { href: ROUTES.adminDashboard, label: "Genel Bakış", icon: "layout-dashboard" },
    { href: ROUTES.adminIssues, label: "Bildirim Yönetimi", icon: "clipboard-list" },
    { href: ROUTES.adminAnalysis, label: "Mekânsal Analiz", icon: "layers" },
    { href: ROUTES.adminPriority, label: "Bakım Öncelikleri", icon: "chart-column" },
  ];

  const nav = el(
    "nav",
    { className: "admin-nav", "aria-label": "Yönetici menüsü" },
    links.map((item) =>
      el(
        "a",
        {
          className: "admin-nav-link",
          href: item.href,
          "aria-current": isCurrentPath(item.href) ? "page" : undefined,
        },
        [createIcon(item.icon, "icon icon-sm"), el("span", { text: item.label })]
      )
    )
  );

  const footerNav = el("div", { className: "admin-sidebar-footer" }, [
    el("a", { className: "admin-nav-link", href: ROUTES.map }, [
      createIcon("map", "icon icon-sm"),
      el("span", { text: "Kampüs Haritası" }),
    ]),
  ]);

  sidebarEl.append(brand, nav, footerNav);

  const closeSidebar = () => {
    sidebarEl.classList.remove("is-open");
    if (backdropEl) backdropEl.classList.remove("is-open");
    if (toggleBtn) toggleBtn.setAttribute("aria-expanded", "false");
  };

  if (toggleBtn) {
    toggleBtn.addEventListener("click", () => {
      const opening = !sidebarEl.classList.contains("is-open");
      sidebarEl.classList.toggle("is-open", opening);
      if (backdropEl) backdropEl.classList.toggle("is-open", opening);
      toggleBtn.setAttribute("aria-expanded", String(opening));
    });
  }

  if (backdropEl) {
    backdropEl.addEventListener("click", closeSidebar);
  }

  document.addEventListener("keydown", (evt) => {
    if (evt.key === "Escape" && sidebarEl.classList.contains("is-open")) {
      closeSidebar();
      if (toggleBtn) toggleBtn.focus();
    }
  });
}

export function mountFooter(footerEl) {
  if (!footerEl) return;
  footerEl.textContent = "";
  const footer = el("footer", { className: "site-footer", role: "contentinfo" }, [
    el("span", {}, [el("strong", { text: "Kampüs360" }), " · ", ACADEMIC_DISCLAIMER]),
    el("span", { text: "Pilot çalışma bölgesi: Sakarya Üniversitesi Esentepe Kampüsü" }),
  ]);
  footerEl.appendChild(footer);
}
