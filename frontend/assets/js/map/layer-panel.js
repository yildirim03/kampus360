/**
 * Kampüs360 — Felt Referanslı Sade Katman Kontrol Paneli ve Lejant Bileşeni
 * Tüm kampüs referans katmanları ve Sorun Bildirimleri katmanı bağımsız açılıp kapatılabilir.
 */

import { ISSUE_STATUSES } from "../core/constants.js";
import { createIcon, el } from "../components/ui.js";
import { CAMPUS_LEGEND_ITEMS } from "./geoserver-layers.js";

function createSwatch(item) {
  if (!item) {
    return el("span", { className: "layer-swatch layer-swatch--base", "aria-hidden": "true" });
  }
  const swatch = el("span", {
    className: `layer-swatch layer-swatch--${item.swatchType}`,
    "aria-hidden": "true",
  });
  if (item.stroke) {
    swatch.style.setProperty("--swatch-stroke", item.stroke);
  }
  if (item.fill) {
    swatch.style.setProperty("--swatch-fill", item.fill);
  }
  return swatch;
}

export function mountLayerPanel({
  panelEl,
  toggleBtn,
  campusMap,
  namedBuildingCount = 0,
  includeIssuesOverlay = true,
  onUserLayerToggle = null,
}) {
  if (!panelEl || !campusMap) return null;

  const legendMap = new Map(CAMPUS_LEGEND_ITEMS.map((item) => [item.id, item]));
  legendMap.set("issuesOverlay", {
    id: "issuesOverlay",
    label: "Sorun Bildirimleri",
    swatchType: "marker",
    stroke: "#0F172A",
    fill: "#2563EB",
  });

  const rows = [
    ...(includeIssuesOverlay
      ? [
          {
            id: "issuesOverlay",
            label: "Sorun Bildirimleri",
            hint: "Aktif filtrelere uyan kayıtlı kampüs bildirimleri",
            checked: true,
          },
        ]
      : []),
    {
      id: "osm",
      label: "OpenStreetMap Altlık",
      hint: "Harici altlık haritası (internet gerektirir)",
      checked: true,
    },
    {
      id: "boundary",
      label: "Kampüs Sınırı",
      hint: "SAÜ Esentepe yerleşke sınırı",
      checked: true,
    },
    {
      id: "buildings",
      label: "Kampüs Binaları",
      hint:
        namedBuildingCount > 0
          ? `Yakın ölçekte ${namedBuildingCount} adlandırılmış bina etiketi gösterilir`
          : "Mevcut bina poligonları ve kayıtlı etiketler",
      checked: true,
    },
    {
      id: "vehicleRoads",
      label: "Araç Yolları",
      hint: "Kampüs içi araç ulaşım ağı",
      checked: true,
    },
    {
      id: "pedestrianRoads",
      label: "Yaya Yolları",
      hint: "Yürüyüş yolları, geçitler ve merdivenler",
      checked: true,
    },
  ];

  panelEl.textContent = "";

  const closeBtn = el(
    "button",
    {
      type: "button",
      className: "layer-panel-close",
      "aria-label": "Katman panelini kapat",
    },
    [createIcon("x", "icon icon-sm")]
  );

  const header = el("div", { className: "layer-panel-header" }, [
    el("div", { className: "layer-panel-title-wrap" }, [
      createIcon("layers", "icon icon-sm"),
      el("h2", { className: "layer-panel-title", text: "Harita Katmanları" }),
    ]),
    closeBtn,
  ]);

  const checkboxes = new Map();
  const list = el("div", { className: "layer-panel-list" });
  rows.forEach((row) => {
    const inputId = `layer-toggle-${row.id}`;
    const checkbox = el("input", {
      type: "checkbox",
      id: inputId,
      className: "layer-checkbox",
    });
    checkbox.checked = row.checked;
    checkboxes.set(row.id, checkbox);
    checkbox.addEventListener("change", () => {
      campusMap.setLayerVisible(row.id, checkbox.checked);
      if (typeof onUserLayerToggle === "function") {
        onUserLayerToggle(row.id, checkbox.checked);
      }
    });

    const itemEl = el("label", { className: "layer-row", for: inputId }, [
      checkbox,
      createSwatch(legendMap.get(row.id)),
      el("span", { className: "layer-row-text" }, [
        el("span", { className: "layer-row-label", text: row.label }),
        el("span", { className: "layer-row-hint", text: row.hint }),
      ]),
    ]);
    list.appendChild(itemEl);
  });

  // 5 Bildirim Durumu Lejantı (yalnızca bildirim katmanı aktifse göster)
  if (includeIssuesOverlay) {
    const statusLegend = el("div", { className: "layer-status-legend" }, [
      el("div", { className: "layer-status-legend-title", text: "Bildirim Durum İşaretçileri" }),
      el(
        "div",
        { className: "layer-status-legend-grid" },
        Object.values(ISSUE_STATUSES).map((st) =>
          el("span", { className: "layer-status-chip" }, [
            el("span", {
              className: "layer-status-dot",
              style: `background-color: ${st.accent};`,
              "aria-hidden": "true",
            }),
            el("span", { text: st.label }),
          ])
        )
      ),
    ]);
    panelEl.append(header, list, statusLegend);
  } else {
    panelEl.append(header, list);
  }

  const setOpen = (open) => {
    panelEl.hidden = !open;
    if (toggleBtn) {
      toggleBtn.setAttribute("aria-expanded", String(open));
      toggleBtn.classList.toggle("is-active", open);
    }
  };

  setOpen(false);

  if (toggleBtn) {
    toggleBtn.addEventListener("click", (evt) => {
      evt.stopPropagation();
      setOpen(panelEl.hidden);
    });
  }

  closeBtn.addEventListener("click", () => {
    setOpen(false);
    if (toggleBtn) toggleBtn.focus();
  });

  document.addEventListener("keydown", (evt) => {
    if (evt.key === "Escape" && !panelEl.hidden) {
      setOpen(false);
      if (toggleBtn) toggleBtn.focus();
    }
  });

  const syncLayerCheckbox = (layerId, checked) => {
    const cb = checkboxes.get(layerId);
    if (cb) cb.checked = Boolean(checked);
  };

  return { setOpen, syncLayerCheckbox };
}

export function mountMapLegend(containerEl) {
  if (!containerEl) return;
  containerEl.textContent = "";

  CAMPUS_LEGEND_ITEMS.forEach((item) => {
    containerEl.appendChild(
      el("span", { className: "map-legend-item" }, [
        createSwatch(item),
        el("span", { text: item.label }),
      ])
    );
  });
}
