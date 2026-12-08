/**
 * Kampüs360 — Yeniden Kullanılabilir OpenLayers Kampüs Haritası Modülü
 * Öğrenci haritası, yönetici genel bakış ve mekânsal analiz ekranlarında ortak kullanılır.
 */

import { getCampusCenter3857, getCampusExtent3857 } from "./campus-config.js";
import { createCampusReferenceLayers } from "./geoserver-layers.js";

export function createCampusMap({
  targetEl,
  scaleTargetEl = null,
  campusConfig,
  includeOsm = true,
  fitPadding = [36, 36, 36, 36],
  onStatusChange,
} = {}) {
  const ol = window.ol;
  if (!ol) {
    throw new Error("Yerel OpenLayers kütüphanesi yüklenemedi.");
  }
  if (!targetEl) {
    throw new Error("Harita hedef öğesi bulunamadı.");
  }

  const campus = campusConfig.campus;
  const campusExtent3857 = getCampusExtent3857(campus);
  const campusCenter3857 = getCampusCenter3857(campus);
  if (!campusExtent3857 || !campusCenter3857) {
    throw new Error("Kampüs koordinat bilgisi geçersiz.");
  }

  const status = {
    pendingWmsCount: 0,
    wmsErrors: new Set(),
    osmErrorCount: 0,
    osmLoaded: false,
  };

  const emitStatus = () => {
    if (typeof onStatusChange === "function") {
      const osmLayer = layerRegistry.get("osm");
      const osmVisible = Boolean(osmLayer && osmLayer.getVisible());
      onStatusChange({
        loading: status.pendingWmsCount > 0,
        wmsError: status.wmsErrors.size > 0,
        failedLayers: Array.from(status.wmsErrors),
        osmOffline: osmVisible && !status.osmLoaded && status.osmErrorCount >= 2,
      });
    }
  };

  const layers = createCampusReferenceLayers({
    includeOsm,
    onOsmLoad: () => {
      status.osmLoaded = true;
      status.osmErrorCount = 0;
      emitStatus();
    },
    onOsmError: () => {
      status.osmErrorCount += 1;
      emitStatus();
    },
    onWmsLoadStart: (id) => {
      status.pendingWmsCount += 1;
      status.wmsErrors.delete(id);
      emitStatus();
    },
    onWmsLoadEnd: (id) => {
      status.pendingWmsCount = Math.max(0, status.pendingWmsCount - 1);
      status.wmsErrors.delete(id);
      emitStatus();
    },
    onWmsLoadError: (id) => {
      status.pendingWmsCount = Math.max(0, status.pendingWmsCount - 1);
      status.wmsErrors.add(id);
      emitStatus();
    },
  });

  // Aşama 6.3.2 / 6.3.3 ve yönetici analizleri için hazır boş overlay vektör katmanı
  const issuesOverlayLayer = new ol.layer.Vector({
    source: new ol.source.Vector(),
    zIndex: 40,
    visible: true,
    properties: {
      id: "issuesOverlay",
      title: "Sorun Bildirimleri",
      group: "overlay",
    },
  });

  const layerRegistry = new Map();
  layers.forEach((layer) => layerRegistry.set(layer.get("id"), layer));
  layerRegistry.set("issuesOverlay", issuesOverlayLayer);

  const controls = [];
  if (scaleTargetEl) {
    controls.push(
      new ol.control.ScaleLine({
        units: "metric",
        bar: false,
        minWidth: 72,
        target: scaleTargetEl,
      })
    );
  }

  const view = new ol.View({
    projection: "EPSG:3857",
    center: campusCenter3857,
    zoom: Number(campus.default_zoom) || 16,
    minZoom: 13,
    maxZoom: 20,
    constrainResolution: false,
  });

  const map = new ol.Map({
    target: targetEl,
    layers: [...layers, issuesOverlayLayer],
    view,
    controls,
    interactions: ol.interaction.defaults.defaults({
      altShiftDragRotate: false,
      pinchRotate: false,
    }),
  });

  const fitToCampus = ({ animate = false } = {}) => {
    map.updateSize();
    const size = map.getSize();
    if (!size || size[0] <= 0 || size[1] <= 0) {
      view.setCenter(campusCenter3857);
      view.setZoom(Number(campus.default_zoom) || 16);
      return;
    }
    view.fit(campusExtent3857, {
      size,
      padding: fitPadding,
      maxZoom: 17.5,
      duration: animate ? 260 : 0,
    });
  };

  fitToCampus({ animate: false });

  let resizeObserver = null;
  if (typeof ResizeObserver === "function") {
    resizeObserver = new ResizeObserver(() => {
      map.updateSize();
    });
    resizeObserver.observe(targetEl);
  }

  const setLayerVisible = (layerId, visible) => {
    const layer = layerRegistry.get(layerId);
    if (!layer) return;
    layer.setVisible(Boolean(visible));
    if (visible && status.wmsErrors.has(layerId)) {
      status.wmsErrors.delete(layerId);
    }
    emitStatus();
  };

  const setLayerOpacity = (layerId, opacity) => {
    const layer = layerRegistry.get(layerId);
    if (!layer) return;
    const raw = Number(opacity);
    const clamped = Number.isFinite(raw) ? Math.min(1, Math.max(0, raw)) : 1;
    layer.setOpacity(clamped);
  };

  const getLayerOpacity = (layerId) => {
    const layer = layerRegistry.get(layerId);
    if (!layer || typeof layer.getOpacity !== "function") return 1;
    const val = Number(layer.getOpacity());
    return Number.isFinite(val) ? val : 1;
  };

  const registerOverlayLayer = (id, layer) => {
    if (!id || !layer) return;
    if (layerRegistry.has(id)) {
      map.removeLayer(layerRegistry.get(id));
    }
    layer.set("id", id);
    layerRegistry.set(id, layer);
    map.addLayer(layer);
  };

  const prefersReducedMotion = () =>
    Boolean(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);

  const zoomBy = (delta) => {
    const current = view.getZoom();
    if (typeof current !== "number") return;
    view.animate({ zoom: current + delta, duration: prefersReducedMotion() ? 0 : 180 });
  };

  return {
    map,
    view,
    campusExtent3857,
    campusCenter3857,
    fitToCampus,
    zoomIn: () => zoomBy(1),
    zoomOut: () => zoomBy(-1),
    setLayerVisible,
    setLayerOpacity,
    getLayerOpacity,
    getLayer: (id) => layerRegistry.get(id) || null,
    getIssuesOverlayLayer: () => issuesOverlayLayer,
    registerOverlayLayer,
    refreshWmsLayers: () => {
      status.wmsErrors.clear();
      layerRegistry.forEach((layer) => {
        if (layer.get("group") === "campus" && layer.getVisible()) {
          const src = layer.getSource();
          if (src && typeof src.refresh === "function") {
            src.refresh();
          }
        }
      });
      emitStatus();
    },
    updateSize: () => map.updateSize(),
    destroy: () => {
      if (resizeObserver) resizeObserver.disconnect();
      map.setTarget(null);
    },
  };
}
