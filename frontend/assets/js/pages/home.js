/**
 * Kampüs360 — Ana Sayfa Gerçek Kampüs Haritası Önizlemesi (/)
 * Aşama 6.3.1: Temsili SVG yerine /api/campus/config ve /api/geoserver/wfs üzerinden
 * alınan gerçek SAÜ Esentepe Kampüsü sınırı, binaları ve yollarını çizer.
 * Sahte sorun işaretçisi veya sahte istatistik içermez; çevrimdışı ortamda da çalışır.
 */

import { initShell } from "./shell.js";
import { fetchCampusConfig, getCampusCenter3857, getCampusExtent3857 } from "../map/campus-config.js";
import {
  GEOSERVER_LAYERS,
  PEDESTRIAN_HIGHWAY_TYPES,
  fetchGeoServerWfsGeoJson,
} from "../map/geoserver-layers.js";
import { mountMapLegend } from "../map/layer-panel.js";

const PEDESTRIAN_SET = new Set(PEDESTRIAN_HIGHWAY_TYPES);

function createPreviewMap({ targetEl, campusConfig, boundaryJson, roadsJson, buildingsJson }) {
  const ol = window.ol;
  if (!ol) {
    throw new Error("Yerel OpenLayers kütüphanesi yüklenemedi.");
  }

  const format = new ol.format.GeoJSON();
  const readFeatures = (geojson) =>
    format.readFeatures(geojson, {
      dataProjection: "EPSG:4326",
      featureProjection: "EPSG:3857",
    });

  const boundaryLayer = new ol.layer.Vector({
    source: new ol.source.Vector({ features: readFeatures(boundaryJson) }),
    zIndex: 10,
    style: new ol.style.Style({
      fill: new ol.style.Fill({ color: "rgba(15, 118, 110, 0.04)" }),
      stroke: new ol.style.Stroke({
        color: "#0F766E",
        width: 2.2,
        lineDash: [8, 4],
      }),
    }),
  });

  const vehicleStyle = new ol.style.Style({
    stroke: new ol.style.Stroke({
      color: "#C9A36A",
      width: 2,
      lineCap: "round",
    }),
  });

  const pedestrianStyle = new ol.style.Style({
    stroke: new ol.style.Stroke({
      color: "#459B85",
      width: 1.5,
      lineDash: [5, 3],
    }),
  });

  const roadsLayer = new ol.layer.Vector({
    source: new ol.source.Vector({ features: readFeatures(roadsJson) }),
    zIndex: 20,
    style: (feature) => {
      const htype = String(feature.get("highway_type") || "").toLowerCase();
      return PEDESTRIAN_SET.has(htype) ? pedestrianStyle : vehicleStyle;
    },
  });

  const buildingsLayer = new ol.layer.Vector({
    source: new ol.source.Vector({ features: readFeatures(buildingsJson) }),
    zIndex: 30,
    style: new ol.style.Style({
      fill: new ol.style.Fill({ color: "rgba(163, 185, 212, 0.85)" }),
      stroke: new ol.style.Stroke({ color: "#52769B", width: 1 }),
    }),
  });

  const extent3857 = getCampusExtent3857(campusConfig.campus);
  const center3857 = getCampusCenter3857(campusConfig.campus);

  const view = new ol.View({
    projection: "EPSG:3857",
    center: center3857,
    zoom: Number(campusConfig.campus.default_zoom) || 16,
    constrainResolution: false,
  });

  const map = new ol.Map({
    target: targetEl,
    layers: [boundaryLayer, roadsLayer, buildingsLayer],
    view,
    controls: [],
    interactions: [],
  });

  const fitPreview = () => {
    map.updateSize();
    const size = map.getSize();
    if (extent3857 && size && size[0] > 0 && size[1] > 0) {
      view.fit(extent3857, { size, padding: [18, 18, 18, 18] });
    }
  };

  fitPreview();

  if (typeof ResizeObserver === "function") {
    const ro = new ResizeObserver(() => fitPreview());
    ro.observe(targetEl);
  }

  return map;
}

async function initHomePage() {
  await initShell();

  const targetEl = document.getElementById("home-campus-preview");
  const statusEl = document.getElementById("home-preview-status");
  const statusTextEl = document.getElementById("home-preview-status-text");
  const retryBtn = document.getElementById("home-preview-retry");
  const legendEl = document.getElementById("home-preview-legend");

  mountMapLegend(legendEl);

  if (!targetEl) return;

  const loadPreview = async () => {
    if (statusEl) statusEl.hidden = false;
    if (statusTextEl) statusTextEl.textContent = "Esentepe Kampüsü harita verileri yükleniyor...";
    if (retryBtn) retryBtn.hidden = true;

    try {
      const [campusConfig, boundaryJson, roadsJson, buildingsJson] = await Promise.all([
        fetchCampusConfig(),
        fetchGeoServerWfsGeoJson(GEOSERVER_LAYERS.campusBoundary),
        fetchGeoServerWfsGeoJson(GEOSERVER_LAYERS.campusRoads),
        fetchGeoServerWfsGeoJson(GEOSERVER_LAYERS.campusBuildings),
      ]);

      targetEl.textContent = "";
      createPreviewMap({
        targetEl,
        campusConfig,
        boundaryJson,
        roadsJson,
        buildingsJson,
      });

      if (statusEl) statusEl.hidden = true;
    } catch (err) {
      if (statusTextEl) {
        statusTextEl.textContent =
          (err && err.message) ||
          "Kampüs harita önizlemesi şu anda yüklenemedi. GeoServer servisini kontrol edip tekrar deneyin.";
      }
      if (retryBtn) retryBtn.hidden = false;
    }
  };

  if (retryBtn) {
    retryBtn.addEventListener("click", () => {
      loadPreview();
    });
  }

  await loadPreview();
}

initHomePage();
