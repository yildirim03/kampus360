/**
 * Kampüs360 — Kalıcı Sorun Bildirimleri Harita Katmanı (issuesOverlay)
 *
 * Tek kaynak ilkesi:
 *   Öğrenci haritasında bildirim işaretçileri yalnızca bu vektör katmanı
 *   üzerinden çizilir; GeoServer WMS ile çift çizim yapılmaz.
 *   Durumlar yalnızca renkle değil, yüksek kontrastlı kontur, durum sembolü
 *   ve seçili odak etiketiyle ayrıştırılır.
 */

import { ISSUE_STATUSES } from "../core/constants.js";

const STATUS_GLYPHS = Object.freeze({
  open: "•",
  in_review: "…",
  planned: "◆",
  resolved: "✓",
  rejected: "×",
});

function truncateLabel(text, maxLen = 28) {
  const s = String(text || "").trim();
  if (s.length <= maxLen) return s;
  return `${s.slice(0, maxLen - 1)}…`;
}

export function createIssuesLayerController({
  campusMap,
  isPickingActive,
  onSelectIssue,
}) {
  const ol = window.ol;
  if (!ol || !campusMap) {
    throw new Error("Bildirim harita katmanı başlatılamadı.");
  }

  const overlayLayer = campusMap.getIssuesOverlayLayer();
  const source = overlayLayer.getSource();
  const map = campusMap.map;
  const targetEl = map.getTargetElement();

  let selectedIssueId = null;
  let hoveredIssueId = null;
  const featureById = new Map();

  const styleFn = (feature) => {
    const id = Number(feature.get("issueId"));
    const status = String(feature.get("status") || "open");
    const title = String(feature.get("title") || "");
    const meta = ISSUE_STATUSES[status] || ISSUE_STATUSES.open;
    const glyph = STATUS_GLYPHS[status] || "•";

    const isSelected = selectedIssueId !== null && id === selectedIssueId;
    const isHovered = hoveredIssueId !== null && id === hoveredIssueId;

    const styles = [];

    if (isSelected) {
      styles.push(
        new ol.style.Style({
          zIndex: 100,
          image: new ol.style.Circle({
            radius: 17,
            fill: new ol.style.Fill({ color: "rgba(20, 43, 73, 0.20)" }),
            stroke: new ol.style.Stroke({ color: "#142B49", width: 2 }),
          }),
        })
      );
    } else if (isHovered) {
      styles.push(
        new ol.style.Style({
          zIndex: 60,
          image: new ol.style.Circle({
            radius: 14,
            fill: new ol.style.Fill({ color: "rgba(37, 99, 235, 0.16)" }),
          }),
        })
      );
    }

    // Dış koyu kontur (mavi binalar ve turuncu yollar üstünde net ayrışma)
    styles.push(
      new ol.style.Style({
        zIndex: isSelected ? 101 : isHovered ? 61 : 20,
        image: new ol.style.Circle({
          radius: isSelected ? 11.5 : 9.5,
          fill: new ol.style.Fill({ color: "#FFFFFF" }),
          stroke: new ol.style.Stroke({ color: "#0F172A", width: 1.5 }),
        }),
      })
    );

    // Ana durum dolgusu + durum sembolü (+ seçiliyse etiket)
    styles.push(
      new ol.style.Style({
        zIndex: isSelected ? 102 : isHovered ? 62 : 21,
        image: new ol.style.Circle({
          radius: isSelected ? 9 : 7.5,
          fill: new ol.style.Fill({ color: meta.accent }),
        }),
        text: new ol.style.Text({
          text: glyph,
          font: isSelected
            ? "700 11px Inter, sans-serif"
            : "700 10px Inter, sans-serif",
          fill: new ol.style.Fill({ color: "#FFFFFF" }),
          offsetY: status === "in_review" ? -2 : 0.5,
        }),
      })
    );

    if (isSelected && title) {
      styles.push(
        new ol.style.Style({
          zIndex: 103,
          text: new ol.style.Text({
            text: `${meta.label} · ${truncateLabel(title)}`,
            font: "600 11px Inter, sans-serif",
            offsetY: -22,
            fill: new ol.style.Fill({ color: "#0F172A" }),
            stroke: new ol.style.Stroke({ color: "#FFFFFF", width: 3.5 }),
            backgroundFill: new ol.style.Fill({ color: "rgba(255, 255, 255, 0.94)" }),
            backgroundStroke: new ol.style.Stroke({ color: "#CBD5E1", width: 1 }),
            padding: [2, 6, 2, 6],
          }),
        })
      );
    }

    return styles;
  };

  overlayLayer.setStyle(styleFn);

  const setIssues = (issues) => {
    source.clear();
    featureById.clear();

    if (!Array.isArray(issues)) return;

    const features = [];
    issues.forEach((issue) => {
      if (!issue || !issue.location) return;
      const lon = Number(issue.location.lon);
      const lat = Number(issue.location.lat);
      if (!Number.isFinite(lon) || !Number.isFinite(lat)) return;

      const id = Number(issue.id);
      if (featureById.has(id)) return; // Çift çizim garantili engeli

      const coord3857 = ol.proj.fromLonLat([lon, lat]);
      const feat = new ol.Feature({
        geometry: new ol.geom.Point(coord3857),
        issueId: id,
        status: issue.status,
        title: issue.title,
        categoryCode: issue.category ? issue.category.code : "",
      });
      featureById.set(id, feat);
      features.push(feat);
    });

    if (features.length > 0) {
      source.addFeatures(features);
    }

    if (selectedIssueId !== null && !featureById.has(selectedIssueId)) {
      selectedIssueId = null;
    }
    overlayLayer.changed();
  };

  const focusIssue = (issueId, { minZoom = 17.2, animate = true } = {}) => {
    const feat = featureById.get(Number(issueId));
    if (!feat) return false;
    const geom = feat.getGeometry();
    if (!geom) return false;
    const coord = geom.getCoordinates();
    const currentZoom = campusMap.view.getZoom() || 16;
    campusMap.view.animate({
      center: coord,
      zoom: Math.max(currentZoom, minZoom),
      duration: animate ? 280 : 0,
    });
    return true;
  };

  const focusLonLat = (lon, lat, { minZoom = 17.2, animate = true } = {}) => {
    if (!Number.isFinite(lon) || !Number.isFinite(lat)) return;
    const coord = ol.proj.fromLonLat([lon, lat]);
    const currentZoom = campusMap.view.getZoom() || 16;
    campusMap.view.animate({
      center: coord,
      zoom: Math.max(currentZoom, minZoom),
      duration: animate ? 280 : 0,
    });
  };

  const setSelectedIssue = (issueId, { focus = false } = {}) => {
    selectedIssueId = issueId === null || issueId === undefined ? null : Number(issueId);
    overlayLayer.changed();
    if (focus && selectedIssueId !== null) {
      focusIssue(selectedIssueId);
    }
  };

  const handleClick = (evt) => {
    if (typeof isPickingActive === "function" && isPickingActive()) return;
    if (!overlayLayer.getVisible()) return;

    let hitId = null;
    map.forEachFeatureAtPixel(
      evt.pixel,
      (feature) => {
        const id = feature.get("issueId");
        if (id !== undefined && id !== null) {
          hitId = Number(id);
          return true;
        }
        return false;
      },
      {
        layerFilter: (layer) => layer === overlayLayer,
        hitTolerance: 7,
      }
    );

    if (hitId !== null) {
      setSelectedIssue(hitId, { focus: false });
      if (typeof onSelectIssue === "function") {
        onSelectIssue(hitId);
      }
    }
  };

  const handlePointerMove = (evt) => {
    if (evt.dragging) return;
    if (typeof isPickingActive === "function" && isPickingActive()) {
      if (hoveredIssueId !== null) {
        hoveredIssueId = null;
        overlayLayer.changed();
      }
      return;
    }
    if (!overlayLayer.getVisible()) return;

    let hitId = null;
    map.forEachFeatureAtPixel(
      evt.pixel,
      (feature) => {
        const id = feature.get("issueId");
        if (id !== undefined && id !== null) {
          hitId = Number(id);
          return true;
        }
        return false;
      },
      {
        layerFilter: (layer) => layer === overlayLayer,
        hitTolerance: 7,
      }
    );

    if (hitId !== hoveredIssueId) {
      hoveredIssueId = hitId;
      overlayLayer.changed();
    }
    if (targetEl && !(typeof isPickingActive === "function" && isPickingActive())) {
      targetEl.style.cursor = hitId !== null ? "pointer" : "";
    }
  };

  map.on("singleclick", handleClick);
  map.on("pointermove", handlePointerMove);

  return {
    setIssues,
    setSelectedIssue,
    focusIssue,
    focusLonLat,
    getSelectedIssueId: () => selectedIssueId,
    getFeatureCount: () => source.getFeatures().length,
    destroy: () => {
      map.un("singleclick", handleClick);
      map.un("pointermove", handlePointerMove);
    },
  };
}
