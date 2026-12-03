/**
 * Kampüs360 — Öğrenci Kampüs Haritası Sayfası (/harita)
 * Aşama 6.3.1 + 6.3.2: Canlı kampüs haritası, katman yönetimi, harita üzerinde konum seçimi,
 * PostGIS mekânsal doğrulama (/api/issues/nearby) ve sorun bildirme akışı (POST /api/issues).
 */

import { initShell } from "./shell.js";
import { ROUTES } from "../core/constants.js";
import { createStatusBadge, el } from "../components/ui.js";
import { fetchCampusConfig } from "../map/campus-config.js";
import { createCampusMap } from "../map/campus-map.js";
import { mountLayerPanel, mountMapLegend } from "../map/layer-panel.js";
import { createLocationPicker } from "../map/location-picker.js";
import { createIssueReportController } from "../map/issue-report.js";

function populateCategoryOptions(selectEl, categories) {
  if (!selectEl || !Array.isArray(categories)) return;
  selectEl.textContent = "";
  const allOpt = document.createElement("option");
  allOpt.value = "";
  allOpt.textContent = "Tümü";
  selectEl.appendChild(allOpt);

  categories.forEach((cat) => {
    const opt = document.createElement("option");
    opt.value = cat.code;
    opt.textContent = cat.name;
    selectEl.appendChild(opt);
  });
}

function setMobileWorkspaceView(targetView, campusMap) {
  const workspace = document.querySelector("[data-mobile-view]");
  if (!workspace) return;
  workspace.setAttribute("data-mobile-view", targetView);

  document.querySelectorAll("[data-switch-view]").forEach((btn) => {
    const active = btn.getAttribute("data-switch-view") === targetView;
    btn.classList.toggle("btn-primary", active);
    btn.classList.toggle("btn-secondary", !active);
    btn.setAttribute("aria-pressed", String(active));
  });

  if (targetView === "map" && campusMap) {
    requestAnimationFrame(() => campusMap.updateSize());
  }
}

function appendSessionCreatedIssue(containerEl, issue) {
  if (!containerEl || !issue) return;
  containerEl.hidden = false;
  if (!containerEl.querySelector(".session-created-heading")) {
    containerEl.appendChild(
      el("div", {
        className: "session-created-heading",
        text: "Bu oturumda oluşturulan bildirimler",
      })
    );
  }
  const card = el("article", { className: "session-created-item" }, [
    el("div", { className: "similar-item-top" }, [
      el("strong", { className: "similar-item-title", text: `#${issue.id} · ${issue.title}` }),
      createStatusBadge(issue.status),
    ]),
    el("div", { className: "similar-item-meta" }, [
      el("span", { text: (issue.category && issue.category.name) || "" }),
      el("span", { text: "·" }),
      el("span", {
        text:
          issue.building && issue.building.name
            ? issue.building.name
            : "Konum haritada işaretlendi",
      }),
    ]),
  ]);
  containerEl.appendChild(card);
}

async function initMapPage() {
  const session = await initShell();

  const mapEl = document.getElementById("campus-map");
  const scaleTargetEl = document.getElementById("map-scale-target");
  const legendEl = document.getElementById("map-legend");
  const layerPanelEl = document.getElementById("map-layer-panel");
  const layersBtn = document.getElementById("btn-map-layers");
  const zoomInBtn = document.getElementById("btn-map-zoom-in");
  const zoomOutBtn = document.getElementById("btn-map-zoom-out");
  const resetBtn = document.getElementById("btn-map-reset");
  const loadingPill = document.getElementById("map-loading-pill");
  const osmOfflinePill = document.getElementById("map-osm-offline-pill");
  const errorPill = document.getElementById("map-error-pill");
  const errorTextEl = document.getElementById("map-error-text");
  const retryBtn = document.getElementById("map-retry-btn");
  const categorySelect = document.getElementById("map-filter-category");
  const sidebarReportBtn = document.getElementById("sidebar-report-btn");
  const listViewEl = document.getElementById("sidebar-list-view");
  const reportViewEl = document.getElementById("sidebar-report-view");
  const pickBannerEl = document.getElementById("map-pick-banner");
  const pickBannerTextEl = document.getElementById("map-pick-banner-text");
  const pickBannerDoneBtn = document.getElementById("map-pick-banner-done");
  const pickBannerCancelBtn = document.getElementById("map-pick-banner-cancel");
  const mobileListLabel = document.getElementById("mobile-list-switch-label");
  const sessionCreatedListEl = document.getElementById("session-created-list");

  if (!mapEl) return;

  mountMapLegend(legendEl);

  let campusMap = null;
  let reportController = null;

  const setError = (message) => {
    if (!errorPill || !errorTextEl) return;
    if (message) {
      errorTextEl.textContent = message;
      errorPill.hidden = false;
    } else {
      errorPill.hidden = true;
    }
  };

  const openReportFlow = () => {
    if (!session || !session.authenticated) {
      window.location.assign(`${ROUTES.login}?next=${encodeURIComponent(ROUTES.map)}`);
      return;
    }
    if (!reportController) return;
    if (mobileListLabel) mobileListLabel.textContent = "Sorun Formu";
    reportController.start();
  };

  if (sidebarReportBtn) {
    sidebarReportBtn.addEventListener("click", openReportFlow);
  }
  window.addEventListener("kampus360:open-report", openReportFlow);

  const bootMap = async () => {
    setError("");
    if (loadingPill) loadingPill.hidden = false;

    try {
      const config = await fetchCampusConfig();
      populateCategoryOptions(categorySelect, config.categories);

      campusMap = createCampusMap({
        targetEl: mapEl,
        scaleTargetEl,
        campusConfig: config,
        includeOsm: true,
        fitPadding: [44, 56, 64, 44],
        onStatusChange: (st) => {
          if (loadingPill) loadingPill.hidden = !st.loading;
          if (osmOfflinePill) osmOfflinePill.hidden = !st.osmOffline;
          if (st.wmsError) {
            setError("Yerel GeoServer harita katmanlarına şu anda ulaşılamıyor.");
          } else {
            setError("");
          }
        },
      });

      const namedCount = Array.isArray(config.named_buildings) ? config.named_buildings.length : 0;
      mountLayerPanel({
        panelEl: layerPanelEl,
        toggleBtn: layersBtn,
        campusMap,
        namedBuildingCount: namedCount,
      });

      const locationPicker = createLocationPicker({
        campusMap,
        onPick: (coords) => {
          if (reportController) {
            reportController.handleLocationPicked(coords);
          }
        },
      });

      reportController = createIssueReportController({
        listViewEl,
        reportViewEl,
        pickBannerEl,
        pickBannerTextEl,
        pickBannerDoneBtn,
        pickBannerCancelBtn,
        locationPicker,
        categories: config.categories,
        onMobileViewSwitch: (view) => setMobileWorkspaceView(view, campusMap),
        onIssueCreated: (issue) => {
          appendSessionCreatedIssue(sessionCreatedListEl, issue);
        },
        onClose: () => {
          if (mobileListLabel) mobileListLabel.textContent = "Bildirim Listesi";
        },
      });

      if (zoomInBtn) zoomInBtn.addEventListener("click", () => campusMap.zoomIn());
      if (zoomOutBtn) zoomOutBtn.addEventListener("click", () => campusMap.zoomOut());
      if (resetBtn) resetBtn.addEventListener("click", () => campusMap.fitToCampus({ animate: true }));

      document.querySelectorAll('[data-switch-view="map"]').forEach((btn) => {
        btn.addEventListener("click", () => {
          requestAnimationFrame(() => {
            if (campusMap) campusMap.updateSize();
          });
        });
      });

      // Sonraki alt aşama (6.3.3) ve testler için modüler referans
      window.__kampus360Map = campusMap;
      window.__kampus360Report = reportController;

      // Başka sayfadan "Sorun Bildir" (?bildir=1) ile gelindiyse doğrudan akışı aç
      const params = new URLSearchParams(window.location.search);
      if (params.get("bildir") === "1") {
        window.history.replaceState({}, "", ROUTES.map);
        openReportFlow();
      }
    } catch (err) {
      if (loadingPill) loadingPill.hidden = true;
      setError(
        (err && err.message) ||
          "Kampüs harita yapılandırması yüklenemedi. Lütfen tekrar deneyin."
      );
    }
  };

  if (retryBtn) {
    retryBtn.addEventListener("click", () => {
      if (campusMap) {
        campusMap.refreshWmsLayers();
      } else {
        bootMap();
      }
    });
  }

  await bootMap();
}

initMapPage();
