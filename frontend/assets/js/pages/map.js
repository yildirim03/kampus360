/**
 * Kampüs360 — Öğrenci Kampüs Haritası Sayfası (/harita)
 * Aşama 6.3.1: /api/campus/config + yerel OpenLayers + GeoServer WMS proxy entegrasyonu,
 * katman yönetimi, harita araçları, dinamik ölçek çubuğu ve çevrimdışı altlık dayanıklılığı.
 */

import { initShell } from "./shell.js";
import { fetchCampusConfig } from "../map/campus-config.js";
import { createCampusMap } from "../map/campus-map.js";
import { mountLayerPanel, mountMapLegend } from "../map/layer-panel.js";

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

async function initMapPage() {
  await initShell();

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

  if (!mapEl) return;

  mountMapLegend(legendEl);

  let campusMap = null;

  const setError = (message) => {
    if (!errorPill || !errorTextEl) return;
    if (message) {
      errorTextEl.textContent = message;
      errorPill.hidden = false;
    } else {
      errorPill.hidden = true;
    }
  };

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

      if (zoomInBtn) zoomInBtn.addEventListener("click", () => campusMap.zoomIn());
      if (zoomOutBtn) zoomOutBtn.addEventListener("click", () => campusMap.zoomOut());
      if (resetBtn) resetBtn.addEventListener("click", () => campusMap.fitToCampus({ animate: true }));

      // Mobil Harita / Liste geçişinde harita görünür olduğunda boyutu yenile
      document.querySelectorAll('[data-switch-view="map"]').forEach((btn) => {
        btn.addEventListener("click", () => {
          requestAnimationFrame(() => {
            if (campusMap) campusMap.updateSize();
          });
        });
      });

      // Sonraki alt aşamalar (6.3.2, 6.3.3) için modüler referans
      window.__kampus360Map = campusMap;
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
