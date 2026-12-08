/**
 * Kampüs360 — Kalıcı Sorun Bildirimleri Harita Katmanı (issuesOverlay)
 *
 * Tek kaynak ilkesi:
 *   Öğrenci ve yönetici genel bakış haritalarında bildirim işaretçileri yalnızca
 *   bu vektör katmanı üzerinden çizilir; GeoServer WMS ile çift çizim yapılmaz.
 *   Aşama 6.6: Aynı koordinattaki veya piksel olarak örtüşen işaretçiler için
 *   gerçek koordinatları değiştirmeden ekran yakınlığı rozeti ve seçim listesi sunar.
 */

import { ISSUE_STATUSES } from "../core/constants.js";
import { createOverlapPicker } from "./overlap-picker.js";

const STATUS_GLYPHS = Object.freeze({
  open: "•",
  in_review: "…",
  planned: "◆",
  resolved: "✓",
  rejected: "×",
});

const OVERLAP_PIXEL_RADIUS = 18;

function prefersReducedMotion() {
  return Boolean(
    window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches
  );
}

function truncateLabel(text, maxLen = 28) {
  const s = String(text || "").trim();
  if (s.length <= maxLen) return s;
  return `${s.slice(0, maxLen - 1)}…`;
}

export function createIssuesLayerController({
  campusMap,
  isPickingActive,
  onSelectIssue,
  onEmptyClick,
}) {
  const ol = window.ol;
  if (!ol || !campusMap) {
    throw new Error("Bildirim harita katmanı başlatılamadı.");
  }

  const overlayLayer = campusMap.getIssuesOverlayLayer();
  const source = overlayLayer.getSource();
  const map = campusMap.map;
  const targetEl = map.getTargetElement();
  const overlapPicker = createOverlapPicker({ campusMap });

  let selectedIssueId = null;
  let hoveredIssueId = null;
  const featureById = new Map();

  // Ekran yakınlığına göre salt görsel örtüşme sayacı önbelleği (gerçek geometriye dokunmaz)
  let cachedResolution = null;
  let cachedVersion = 0;
  let dataVersion = 0;
  let overlapCountById = new Map();

  const recomputeOverlapBadges = (resolution) => {
    if (!Number.isFinite(resolution) || resolution <= 0) return;
    if (cachedResolution === resolution && cachedVersion === dataVersion) return;
    cachedResolution = resolution;
    cachedVersion = dataVersion;
    overlapCountById = new Map();

    const feats = source.getFeatures();
    if (feats.length < 2) return;

    const thresholdSq = Math.pow(OVERLAP_PIXEL_RADIUS * resolution, 2);
    const items = feats.map((f) => ({
      id: Number(f.get("issueId")),
      coord: f.getGeometry().getCoordinates(),
    }));
    const visited = new Set();

    for (let i = 0; i < items.length; i += 1) {
      if (visited.has(items[i].id)) continue;
      const group = [items[i]];
      visited.add(items[i].id);
      for (let j = i + 1; j < items.length; j += 1) {
        if (visited.has(items[j].id)) continue;
        const dx = items[i].coord[0] - items[j].coord[0];
        const dy = items[i].coord[1] - items[j].coord[1];
        if (dx * dx + dy * dy <= thresholdSq) {
          group.push(items[j]);
          visited.add(items[j].id);
        }
      }
      if (group.length >= 2) {
        // En üstteki tek işaretçide grup sayısını göster (seçili varsa öncelik onda)
        const leader =
          group.find((g) => g.id === selectedIssueId) ||
          group.reduce((best, cur) => (cur.id > best.id ? cur : best), group[0]);
        overlapCountById.set(leader.id, group.length);
      }
    }
  };

  const styleFn = (feature, resolution) => {
    recomputeOverlapBadges(resolution);

    const id = Number(feature.get("issueId"));
    const status = String(feature.get("status") || "open");
    const title = String(feature.get("title") || "");
    const meta = ISSUE_STATUSES[status] || ISSUE_STATUSES.open;
    const glyph = STATUS_GLYPHS[status] || "•";

    const isSelected = selectedIssueId !== null && id === selectedIssueId;
    const isHovered = hoveredIssueId !== null && id === hoveredIssueId;
    const overlapCount = overlapCountById.get(id) || 0;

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

    // Dış koyu kontur
    styles.push(
      new ol.style.Style({
        zIndex: isSelected ? 101 : isHovered ? 61 : overlapCount >= 2 ? 35 : 20,
        image: new ol.style.Circle({
          radius: isSelected ? 11.5 : 9.5,
          fill: new ol.style.Fill({ color: "#FFFFFF" }),
          stroke: new ol.style.Stroke({ color: "#0F172A", width: 1.5 }),
        }),
      })
    );

    // Ana durum dolgusu + durum sembolü
    styles.push(
      new ol.style.Style({
        zIndex: isSelected ? 102 : isHovered ? 62 : overlapCount >= 2 ? 36 : 21,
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

    // Örtüşen işaretçiler için ekran yakınlığı sayısal rozeti (PostGIS 30 m analizinden ayrı)
    if (overlapCount >= 2) {
      styles.push(
        new ol.style.Style({
          zIndex: isSelected ? 104 : 40,
          text: new ol.style.Text({
            text: String(overlapCount),
            font: "700 10px Inter, sans-serif",
            offsetX: 11,
            offsetY: -10,
            fill: new ol.style.Fill({ color: "#FFFFFF" }),
            backgroundFill: new ol.style.Fill({ color: "#142B49" }),
            backgroundStroke: new ol.style.Stroke({ color: "#FFFFFF", width: 1.5 }),
            padding: [1, 4, 1, 4],
          }),
        })
      );
    }

    if (isSelected && title) {
      styles.push(
        new ol.style.Style({
          zIndex: 103,
          text: new ol.style.Text({
            text: `${meta.label} · ${truncateLabel(title)}`,
            font: "600 11px Inter, sans-serif",
            offsetY: -24,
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
    overlapPicker.close();
    source.clear();
    featureById.clear();
    dataVersion += 1;

    if (!Array.isArray(issues)) return;

    const features = [];
    issues.forEach((issue) => {
      if (!issue || !issue.location) return;
      const lon = Number(issue.location.lon);
      const lat = Number(issue.location.lat);
      if (!Number.isFinite(lon) || !Number.isFinite(lat)) return;

      const id = Number(issue.id);
      if (featureById.has(id)) return;

      const coord3857 = ol.proj.fromLonLat([lon, lat]);
      const feat = new ol.Feature({
        geometry: new ol.geom.Point(coord3857),
        issueId: id,
        status: issue.status,
        title: issue.title,
        categoryCode: issue.category ? issue.category.code : "",
        categoryName: issue.category ? issue.category.name : "",
        categoryColor: issue.category ? issue.category.color_hex : "",
        isSynthetic: Boolean(issue.is_synthetic),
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
      duration: animate && !prefersReducedMotion() ? 280 : 0,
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
      duration: animate && !prefersReducedMotion() ? 280 : 0,
    });
  };

  const setSelectedIssue = (issueId, { focus = false } = {}) => {
    selectedIssueId = issueId === null || issueId === undefined ? null : Number(issueId);
    dataVersion += 1;
    overlayLayer.changed();
    if (focus && selectedIssueId !== null) {
      focusIssue(selectedIssueId);
    }
  };

  const collectHitsAtPixel = (pixel) => {
    const hitsMap = new Map();
    map.forEachFeatureAtPixel(
      pixel,
      (feature) => {
        const id = feature.get("issueId");
        if (id !== undefined && id !== null) {
          hitsMap.set(Number(id), feature);
        }
        return false; // Tüm örtüşen nesneleri topla
      },
      {
        layerFilter: (layer) => layer === overlayLayer,
        hitTolerance: 10,
      }
    );

    // Maksimum yakınlaştırmada aynı/çok yakın pikseldeki diğer kayıtları da garanti altına al
    if (hitsMap.size > 0) {
      const anchor = Array.from(hitsMap.values())[0];
      const anchorPx = map.getPixelFromCoordinate(anchor.getGeometry().getCoordinates());
      if (Array.isArray(anchorPx)) {
        const maxDistSq = OVERLAP_PIXEL_RADIUS * OVERLAP_PIXEL_RADIUS;
        source.getFeatures().forEach((f) => {
          const fid = Number(f.get("issueId"));
          if (hitsMap.has(fid)) return;
          const fpx = map.getPixelFromCoordinate(f.getGeometry().getCoordinates());
          if (!Array.isArray(fpx)) return;
          const dx = fpx[0] - anchorPx[0];
          const dy = fpx[1] - anchorPx[1];
          if (dx * dx + dy * dy <= maxDistSq) {
            hitsMap.set(fid, f);
          }
        });
      }
    }

    return Array.from(hitsMap.values()).sort(
      (a, b) => Number(b.get("issueId")) - Number(a.get("issueId"))
    );
  };

  const handleClick = (evt) => {
    if (typeof isPickingActive === "function" && isPickingActive()) return;
    if (!overlayLayer.getVisible()) return;

    const hits = collectHitsAtPixel(evt.pixel);
    if (hits.length === 0) {
      overlapPicker.close();
      if (typeof onEmptyClick === "function") {
        onEmptyClick(evt);
      }
      return;
    }

    if (hits.length === 1) {
      overlapPicker.close();
      const hitId = Number(hits[0].get("issueId"));
      setSelectedIssue(hitId, { focus: false });
      if (typeof onSelectIssue === "function") {
        onSelectIssue(hitId);
      }
      return;
    }

    // 2 veya daha fazla örtüşen bildirim: erişilebilir seçim listesi aç
    overlapPicker.open({
      pixel: evt.pixel,
      title: `Bu konumda ${hits.length} bildirim`,
      items: hits.map((f) => {
        const fid = Number(f.get("issueId"));
        return {
          idLabel: `#${fid}`,
          title: String(f.get("title") || ""),
          status: String(f.get("status") || "open"),
          categoryName: String(f.get("categoryName") || f.get("categoryCode") || ""),
          categoryColor: String(f.get("categoryColor") || ""),
          extraBadgeText: f.get("isSynthetic") ? "Test Verisi" : "",
          extraBadgeClass: "synthetic-badge",
          onSelect: () => {
            setSelectedIssue(fid, { focus: false });
            if (typeof onSelectIssue === "function") {
              onSelectIssue(fid);
            }
          },
        };
      }),
    });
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
        hitTolerance: 10,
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
    closeOverlapPicker: () => overlapPicker.close(),
    isOverlapPickerOpen: () => overlapPicker.isOpen(),
    getSelectedIssueId: () => selectedIssueId,
    getFeatureCount: () => source.getFeatures().length,
    destroy: () => {
      overlapPicker.destroy();
      map.un("singleclick", handleClick);
      map.un("pointermove", handlePointerMove);
    },
  };
}
