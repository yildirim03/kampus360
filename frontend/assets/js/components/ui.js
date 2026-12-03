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
