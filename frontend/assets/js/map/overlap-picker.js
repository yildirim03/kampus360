/**
 * Kampüs360 — Örtüşen / Çok Yakın Harita İşaretçileri Seçim Listesi (Aşama 6.6)
 *
 * Aynı koordinatta veya piksel olarak üst üste binen birden fazla bildirim işaretçisine
 * tıklandığında kullanıcıya erişilebilir, klavye ve dokunmatik uyumlu seçim listesi sunar.
 * Gerçek bildirim koordinatlarını, geometrilerini veya PostGIS analizlerini değiştirmez.
 */

import { createIcon, createStatusBadge, el } from "../components/ui.js";

let pickerUidSeq = 0;

export function createOverlapPicker({ campusMap }) {
  const map = campusMap && campusMap.map;
  const targetEl = map && map.getTargetElement();
  const stageEl =
    (targetEl && (targetEl.closest(".map-stage") || targetEl.closest(".admin-map-wrap") || targetEl.parentElement)) ||
    null;

  if (!stageEl) {
    return {
      open: () => {},
      close: () => {},
      isOpen: () => false,
      destroy: () => {},
    };
  }

  const titleId = `map-overlap-title-${++pickerUidSeq}`;
  const popoverEl = el("div", {
    className: "map-overlap-picker",
    role: "dialog",
    "aria-modal": "false",
    "aria-labelledby": titleId,
    hidden: true,
  });
  stageEl.appendChild(popoverEl);

  let isOpenState = false;
  let lastFocusedEl = null;

  const close = ({ restoreFocus = false } = {}) => {
    if (!isOpenState) return;
    isOpenState = false;
    popoverEl.hidden = true;
    popoverEl.textContent = "";
    if (restoreFocus && lastFocusedEl && typeof lastFocusedEl.focus === "function" && document.contains(lastFocusedEl)) {
      lastFocusedEl.focus();
    }
    lastFocusedEl = null;
  };

  const handleDocClick = (evt) => {
    if (!isOpenState) return;
    if (!popoverEl.contains(evt.target)) {
      close({ restoreFocus: false });
    }
  };

  const handleKeyDown = (evt) => {
    if (!isOpenState) return;
    if (evt.key === "Escape") {
      evt.preventDefault();
      close({ restoreFocus: true });
      return;
    }

    const buttons = Array.from(popoverEl.querySelectorAll(".map-overlap-item"));
    if (buttons.length === 0) return;
    const idx = buttons.indexOf(document.activeElement);

    if (evt.key === "ArrowDown") {
      evt.preventDefault();
      const next = idx < 0 || idx >= buttons.length - 1 ? 0 : idx + 1;
      buttons[next].focus();
    } else if (evt.key === "ArrowUp") {
      evt.preventDefault();
      const prev = idx <= 0 ? buttons.length - 1 : idx - 1;
      buttons[prev].focus();
    } else if (evt.key === "Home") {
      evt.preventDefault();
      buttons[0].focus();
    } else if (evt.key === "End") {
      evt.preventDefault();
      buttons[buttons.length - 1].focus();
    }
  };

  const handleMapMoveStart = () => {
    if (isOpenState) {
      close({ restoreFocus: false });
    }
  };

  document.addEventListener("pointerdown", handleDocClick);
  document.addEventListener("keydown", handleKeyDown);
  if (map) {
    map.on("movestart", handleMapMoveStart);
  }

  const open = ({
    pixel = null,
    title = "",
    subtitle = "Ekran yakınlığına göre gruplanan işaretçiler (PostGIS 30 m benzerlik analizinden ayrıdır).",
    items = [],
  }) => {
    if (!Array.isArray(items) || items.length < 2) {
      close({ restoreFocus: false });
      return;
    }

    lastFocusedEl = document.activeElement || targetEl;
    popoverEl.textContent = "";

    const headingText = title || `Bu konumda ${items.length} bildirim`;

    const closeBtn = el(
      "button",
      {
        type: "button",
        className: "layer-panel-close map-overlap-close",
        "aria-label": "Seçim listesini kapat",
        onClick: () => close({ restoreFocus: true }),
      },
      [createIcon("x", "icon icon-sm")]
    );

    const header = el("div", { className: "map-overlap-header" }, [
      el("div", { className: "map-overlap-head-text" }, [
        el("h3", { id: titleId, className: "map-overlap-title", text: headingText }),
        el("p", { className: "map-overlap-subtitle", text: subtitle }),
      ]),
      closeBtn,
    ]);

    const listEl = el("div", {
      className: "map-overlap-list",
      role: "list",
      "aria-label": headingText,
    });

    items.forEach((item) => {
      const topBadges = [el("span", { className: "detail-drawer-id", text: item.idLabel || "" })];
      if (item.status) {
        topBadges.push(createStatusBadge(item.status));
      }
      if (item.extraBadgeText) {
        topBadges.push(
          el("span", {
            className: item.extraBadgeClass || "analysis-scope-chip",
            text: item.extraBadgeText,
          })
        );
      }

      const metaChildren = [];
      if (item.categoryName) {
        metaChildren.push(
          el("span", { className: "detail-category-chip" }, [
            el("span", {
              className: "detail-category-dot",
              style: item.categoryColor ? `background-color: ${item.categoryColor};` : undefined,
              "aria-hidden": "true",
            }),
            el("span", { text: item.categoryName }),
          ])
        );
      }
      if (item.metaText) {
        metaChildren.push(el("span", { className: "text-xs text-muted", text: item.metaText }));
      }

      const btn = el(
        "button",
        {
          type: "button",
          className: "map-overlap-item",
          role: "listitem",
          onClick: () => {
            close({ restoreFocus: false });
            if (typeof item.onSelect === "function") {
              item.onSelect(btn);
            }
          },
        },
        [
          el("div", { className: "map-overlap-item-top" }, topBadges),
          el("span", { className: "map-overlap-item-title", text: item.title || "Başlıksız kayıt" }),
          ...(metaChildren.length > 0 ? [el("div", { className: "map-overlap-item-meta" }, metaChildren)] : []),
        ]
      );
      listEl.appendChild(btn);
    });

    popoverEl.append(header, listEl);
    popoverEl.hidden = false;
    isOpenState = true;

    // Masaüstünde tıklanan piksele yakın ve harita sınırları içinde konumla
    const stageRect = stageEl.getBoundingClientRect();
    const isCompact = stageRect.width < 560;
    if (isCompact || !Array.isArray(pixel)) {
      popoverEl.style.left = "";
      popoverEl.style.top = "";
      popoverEl.classList.add("is-docked");
    } else {
      popoverEl.classList.remove("is-docked");
      const popW = Math.min(320, Math.max(240, stageRect.width - 32));
      const popH = Math.min(320, popoverEl.offsetHeight || 260);
      const pad = 12;
      let left = Number(pixel[0]) + 14;
      if (left + popW > stageRect.width - pad) {
        left = Math.max(pad, Number(pixel[0]) - popW - 14);
      }
      let top = Number(pixel[1]) - 24;
      if (top + popH > stageRect.height - pad) {
        top = Math.max(pad, stageRect.height - popH - pad);
      }
      if (top < pad) top = pad;
      popoverEl.style.left = `${Math.round(left)}px`;
      popoverEl.style.top = `${Math.round(top)}px`;
    }

    const firstBtn = listEl.querySelector(".map-overlap-item");
    if (firstBtn) {
      firstBtn.focus();
    } else {
      closeBtn.focus();
    }
  };

  return {
    open,
    close,
    isOpen: () => isOpenState,
    destroy: () => {
      document.removeEventListener("pointerdown", handleDocClick);
      document.removeEventListener("keydown", handleKeyDown);
      if (map) {
        map.un("movestart", handleMapMoveStart);
      }
      popoverEl.remove();
    },
  };
}
