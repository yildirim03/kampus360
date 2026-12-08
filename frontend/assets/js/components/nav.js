/**
 * Kampüs360 — Rol Bazlı Navigasyon (Oturumsuz, Öğrenci, Yönetici), Kullanıcı Menüsü ve CSRF Çıkış
 */

import { ACADEMIC_DISCLAIMER, ROUTES } from "../core/constants.js";
import { logoutUser } from "../core/auth.js";
import { createIcon, el } from "./ui.js";

function isCurrentPath(targetPath) {
  const current = window.location.pathname.replace(/\/+$/, "") || "/";
  const target = targetPath.replace(/\/+$/, "") || "/";
  return current === target;
}

async function handleLogoutClick(buttonEl, feedbackEl) {
  if (buttonEl) {
    buttonEl.disabled = true;
    buttonEl.setAttribute("aria-busy", "true");
  }
  try {
    const result = await logoutUser();
    const reason = result.expired ? "oturum_bitti" : "cikis";
    window.location.assign(`${ROUTES.login}?durum=${reason}`);
  } catch (err) {
    if (buttonEl) {
      buttonEl.disabled = false;
      buttonEl.removeAttribute("aria-busy");
    }
    const msg = (err && err.message) || "Çıkış işlemi sırasında bir hata oluştu.";
    if (feedbackEl) {
      feedbackEl.textContent = msg;
      feedbackEl.hidden = false;
    } else {
      showTopNotice(msg, "danger");
    }
  }
}

export function showTopNotice(message, variant = "info") {
  let banner = document.getElementById("global-live-notice");
  if (!banner) {
    banner = el("div", {
      id: "global-live-notice",
      className: "global-notice",
      role: variant === "danger" ? "alert" : "status",
      "aria-live": "polite",
    });
    const main = document.getElementById("main-content");
    if (main && main.parentNode) {
      main.parentNode.insertBefore(banner, main);
    } else {
      document.body.prepend(banner);
    }
  }
  banner.textContent = "";
  const iconName = variant === "danger" ? "circle-x" : "info";
  const closeBtn = el(
    "button",
    {
      type: "button",
      className: "global-notice-close",
      "aria-label": "Bildirimi kapat",
      onClick: () => banner.remove(),
    },
    [createIcon("x", "icon icon-sm")]
  );
  banner.append(
    el("div", { className: `global-notice-inner global-notice--${variant}` }, [
      createIcon(iconName, "icon icon-sm"),
      el("span", { text: message }),
      closeBtn,
    ])
  );
}

function createUserMenu(user) {
  const isAdmin = user.role === "admin";
  const displayName = user.full_name || user.email || "Kullanıcı";
  const roleShort = isAdmin ? "Yönetici" : "Kampüs Kullanıcısı";

  const wrapper = el("div", { className: "user-menu" });
  const trigger = el(
    "button",
    {
      type: "button",
      className: "user-menu-trigger",
      "aria-haspopup": "menu",
      "aria-expanded": "false",
    },
    [
      el("span", { className: "user-menu-avatar", "aria-hidden": "true" }, [
        createIcon(isAdmin ? "shield" : "user", "icon icon-sm"),
      ]),
      el("span", { className: "user-menu-meta" }, [
        el("span", { className: "user-menu-name", text: displayName }),
        el("span", { className: "user-menu-role", text: roleShort }),
      ]),
    ]
  );

  const dropdown = el("div", { className: "user-menu-dropdown", role: "menu", hidden: true });
  const headerInfo = el("div", { className: "user-menu-header" }, [
    el("div", { className: "user-menu-header-name", text: displayName }),
    el("div", { className: "user-menu-header-email", text: user.email || "" }),
  ]);
  dropdown.appendChild(headerInfo);

  const menuLinks = isAdmin
    ? [
        { href: ROUTES.adminDashboard, label: "Genel Bakış", icon: "layout-dashboard" },
        { href: ROUTES.adminIssues, label: "Bildirim Yönetimi", icon: "clipboard-list" },
        { href: ROUTES.adminAnalysis, label: "Mekânsal Analiz", icon: "layers" },
        { href: ROUTES.adminPriority, label: "Bakım Öncelikleri", icon: "chart-column" },
        { href: ROUTES.map, label: "Kampüs Haritası", icon: "map" },
        { href: ROUTES.myIssues, label: "Bildirimlerim", icon: "clipboard-list" },
      ]
    : [
        { href: ROUTES.map, label: "Kampüs Haritası", icon: "map" },
        { href: ROUTES.myIssues, label: "Bildirimlerim", icon: "clipboard-list" },
      ];

  menuLinks.forEach((item) => {
    dropdown.appendChild(
      el("a", { className: "user-menu-item", href: item.href, role: "menuitem" }, [
        createIcon(item.icon, "icon icon-sm"),
        el("span", { text: item.label }),
      ])
    );
  });

  const logoutError = el("div", {
    className: "user-menu-error",
    role: "alert",
    hidden: true,
  });
  const logoutBtn = el(
    "button",
    {
      type: "button",
      className: "user-menu-item user-menu-item--danger",
      role: "menuitem",
    },
    [createIcon("log-out", "icon icon-sm"), el("span", { text: "Çıkış Yap" })]
  );
  logoutBtn.addEventListener("click", () => handleLogoutClick(logoutBtn, logoutError));

  dropdown.append(el("div", { className: "user-menu-divider" }), logoutError, logoutBtn);

  const closeMenu = () => {
    dropdown.hidden = true;
    trigger.setAttribute("aria-expanded", "false");
  };

  trigger.addEventListener("click", (evt) => {
    evt.stopPropagation();
    const willOpen = dropdown.hidden;
    dropdown.hidden = !willOpen;
    trigger.setAttribute("aria-expanded", String(willOpen));
  });

  document.addEventListener("click", (evt) => {
    if (!wrapper.contains(evt.target) && !dropdown.hidden) {
      closeMenu();
    }
  });

  document.addEventListener("keydown", (evt) => {
    if (evt.key === "Escape" && !dropdown.hidden) {
      closeMenu();
      trigger.focus();
    }
  });

  wrapper.append(trigger, dropdown);
  return wrapper;
}

export function mountStudentTopbar(mountEl, session) {
  if (!mountEl) return;
  mountEl.textContent = "";

  const header = el("header", { className: "topbar", role: "banner" });
  const isAuth = Boolean(session && session.authenticated && session.user);
  const isAdmin = isAuth && session.user.role === "admin";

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

  const navItems = [{ href: ROUTES.map, label: "Kampüs Haritası", icon: "map" }];
  if (isAuth && !isAdmin) {
    navItems.push({ href: ROUTES.myIssues, label: "Bildirimlerim", icon: "clipboard-list" });
  }
  if (isAdmin) {
    navItems.push(
      { href: ROUTES.adminDashboard, label: "Genel Bakış", icon: "layout-dashboard" },
      { href: ROUTES.adminIssues, label: "Bildirim Yönetimi", icon: "clipboard-list" },
      { href: ROUTES.adminAnalysis, label: "Mekânsal Analiz", icon: "layers" },
      { href: ROUTES.adminPriority, label: "Bakım Öncelikleri", icon: "chart-column" }
    );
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
  if (isAuth) {
    const reportBtn = el(
      "button",
      {
        type: "button",
        id: "nav-report-btn",
        className: "btn btn-primary btn-sm",
        onClick: () => {
          header.classList.remove("is-menu-open");
          menuBtn.setAttribute("aria-expanded", "false");
          if (isCurrentPath(ROUTES.map)) {
            window.dispatchEvent(new CustomEvent("kampus360:open-report"));
          } else {
            window.location.assign(`${ROUTES.map}?bildir=1`);
          }
        },
      },
      [createIcon("plus", "icon icon-sm"), el("span", { text: "Sorun Bildir" })]
    );
    actions.appendChild(reportBtn);

    actions.appendChild(createUserMenu(session.user));

    const quickLogout = el(
      "button",
      {
        type: "button",
        className: "btn btn-secondary btn-sm",
        onClick: () => handleLogoutClick(quickLogout, null),
      },
      [createIcon("log-out", "icon icon-sm"), el("span", { text: "Çıkış Yap" })]
    );
    actions.appendChild(quickLogout);
  } else {
    actions.appendChild(
      el(
        "a",
        {
          className: "btn btn-secondary btn-sm",
          href: ROUTES.login,
          "aria-current": isCurrentPath(ROUTES.login) ? "page" : undefined,
        },
        [createIcon("log-in", "icon icon-sm"), el("span", { text: "Giriş Yap" })]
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

export function mountAdminSidebar(sidebarEl, backdropEl, toggleBtn, session) {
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

  const sidebarLogoutBtn = el(
    "button",
    {
      type: "button",
      className: "admin-nav-link admin-nav-btn",
      onClick: () => handleLogoutClick(sidebarLogoutBtn, null),
    },
    [createIcon("log-out", "icon icon-sm"), el("span", { text: "Çıkış Yap" })]
  );

  const footerNav = el("div", { className: "admin-sidebar-footer" }, [
    el("a", { className: "admin-nav-link", href: `${ROUTES.map}?bildir=1` }, [
      createIcon("plus", "icon icon-sm"),
      el("span", { text: "Sorun Bildir" }),
    ]),
    el("a", { className: "admin-nav-link", href: ROUTES.map }, [
      createIcon("map", "icon icon-sm"),
      el("span", { text: "Kampüs Haritası" }),
    ]),
    sidebarLogoutBtn,
  ]);

  sidebarEl.append(brand, nav, footerNav);

  // Yönetici üst çubuğunda kullanıcı menüsünü bağla
  const adminUserMount = document.getElementById("admin-user-label");
  if (adminUserMount && session && session.authenticated && session.user) {
    adminUserMount.textContent = "";
    adminUserMount.appendChild(createUserMenu(session.user));
  }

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
      if (opening) {
        const firstLink = sidebarEl.querySelector("a, button");
        if (firstLink && typeof firstLink.focus === "function") {
          firstLink.focus();
        }
      }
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
