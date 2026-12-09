/**
 * Kampüs360 — Güvenli DOM ve Ortak UI Bileşen Yardımcıları
 * Tüm metinler XSS'e karşı yalnızca `textContent` ile eklenir; kontrolsüz innerHTML kullanılmaz.
 */

import { ISSUE_STATUSES } from "../core/constants.js";

const SVG_NS = "http://www.w3.org/2000/svg";

export function el(tag, attrs = {}, children = []) {
  const node = document.createElement(tag);
  for (const [key, val] of Object.entries(attrs)) {
    if (val === undefined || val === null || val === false) continue;
    if (key === "className") {
      node.className = String(val);
    } else if (key === "text") {
      node.textContent = String(val);
    } else if (key.startsWith("on") && typeof val === "function") {
      node.addEventListener(key.slice(2).toLowerCase(), val);
    } else if (val === true) {
      node.setAttribute(key, "");
    } else {
      node.setAttribute(key, String(val));
    }
  }
  const items = Array.isArray(children) ? children : [children];
  for (const child of items) {
    if (child === undefined || child === null) continue;
    if (typeof child === "string" || typeof child === "number") {
      node.appendChild(document.createTextNode(String(child)));
    } else {
      node.appendChild(child);
    }
  }
  return node;
}

export function createIcon(name, className = "icon") {
  const svg = document.createElementNS(SVG_NS, "svg");
  svg.setAttribute("class", className);
  svg.setAttribute("aria-hidden", "true");
  svg.setAttribute("focusable", "false");
  const use = document.createElementNS(SVG_NS, "use");
  use.setAttribute("href", `/assets/icons/sprite.svg#icon-${name}`);
  svg.appendChild(use);
  return svg;
}

export function createStatusBadge(statusCode) {
  const meta = ISSUE_STATUSES[statusCode] || {
    label: String(statusCode || "Bilinmiyor"),
    badgeClass: "status-badge",
  };
  return el("span", { className: meta.badgeClass, text: meta.label });
}

export function formatDateTr(isoString) {
  if (!isoString) return "—";
  const dt = new Date(isoString);
  if (Number.isNaN(dt.getTime())) return "—";
  return new Intl.DateTimeFormat("tr-TR", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }).format(dt);
}

export function renderAlert(container, variant, message) {
  if (!container) return;
  container.textContent = "";
  if (!message) return;
  const iconName = variant === "danger" ? "circle-x" : variant === "success" ? "circle-check" : "info";
  const box = el(
    "div",
    { className: `alert alert-${variant}`, role: variant === "danger" ? "alert" : "status" },
    [createIcon(iconName, "icon icon-sm"), el("span", { text: message })]
  );
  container.appendChild(box);
}

export function showToast(message, variant = "info", options = {}) {
  if (typeof document === "undefined" || !message) return null;
  let stack = document.getElementById("k360-toast-stack");
  if (!stack) {
    stack = el("div", {
      id: "k360-toast-stack",
      className: "toast-stack",
      "aria-live": "polite",
    });
    document.body.appendChild(stack);
  }

  while (stack.children.length >= 4) {
    stack.removeChild(stack.firstChild);
  }

  const iconName =
    variant === "danger" ? "circle-x" : variant === "success" ? "circle-check" : "info";
  const duration = Number.isFinite(Number(options.duration)) ? Number(options.duration) : 4000;
  let removed = false;

  const dismiss = () => {
    if (removed) return;
    removed = true;
    toast.remove();
  };

  const closeBtn = el(
    "button",
    {
      type: "button",
      className: "toast-close",
      "aria-label": "Bildirimi kapat",
      onClick: dismiss,
    },
    [createIcon("x", "icon icon-sm")]
  );

  const toast = el(
    "div",
    {
      className: `toast-item toast-item--${variant}`,
      role: variant === "danger" ? "alert" : "status",
    },
    [createIcon(iconName, "icon icon-sm"), el("span", { className: "toast-msg", text: message }), closeBtn]
  );

  stack.appendChild(toast);
  if (duration > 0) {
    window.setTimeout(dismiss, duration);
  }
  return toast;
}

export function createSkeletonRows(rowCount = 4, colCount = 6) {
  const rows = [];
  for (let r = 0; r < rowCount; r += 1) {
    const cells = [];
    for (let c = 0; c < colCount; c += 1) {
      const widthPct = c === 0 ? "78%" : c === colCount - 1 ? "48px" : "62%";
      cells.push(
        el("td", {}, [el("span", { className: "skeleton-line", style: `width: ${widthPct};` })])
      );
    }
    rows.push(el("tr", { className: "skeleton-row", "aria-hidden": "true" }, cells));
  }
  return rows;
}

export function createSkeletonCards(count = 3) {
  const cards = [];
  for (let i = 0; i < count; i += 1) {
    cards.push(
      el("div", { className: "skeleton-card", "aria-hidden": "true" }, [
        el("div", { className: "skeleton-card-head" }, [
          el("span", { className: "skeleton-line", style: "width: 38%; height: 11px;" }),
          el("span", { className: "skeleton-line", style: "width: 64px; height: 18px;" }),
        ]),
        el("span", { className: "skeleton-line", style: "width: 82%; height: 14px;" }),
        el("span", { className: "skeleton-line", style: "width: 54%; height: 11px;" }),
      ])
    );
  }
  return cards;
}
