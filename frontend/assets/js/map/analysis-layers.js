/**
 * Kampüs360 — Mekânsal Analiz Merkezi OpenLayers Katman Yöneticisi (Aşama 6.5.2)
 *
 * İlkeler:
 *   - Aynı anda yalnızca bir ana tematik analiz katmanı etkindir.
 *   - Tüm GeoJSON verileri EPSG:4326 -> EPSG:3857 dönüşümüyle çizilir.
 *   - Bina analizinde referans WMS bina katmanı otomatik gizlenerek çift çizim engellenir.
 *   - Harita singleclick / pointermove dinleyicileri yalnızca bir kez kaydedilir.
 */

import { ISSUE_STATUSES } from "../core/constants.js";
import { createOverlapPicker } from "./overlap-picker.js";

const HEATMAP_GRADIENT = ["#FEF9C3", "#FDE047", "#FB923C", "#EA580C", "#B91C1C"];
const OVERLAP_PIXEL_RADIUS = 18;

function prefersReducedMotion() {
  return Boolean(
    window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches
  );
}

const PRIORITY_PALETTE = Object.freeze({
  high: { fill: "#B91C1C", radius: 10.5, label: "Yüksek (≥ 110)" },
  medium: { fill: "#EA580C", radius: 8.5, label: "Orta (65 ≤ skor < 110)" },
  low: { fill: "#0284C7", radius: 7.0, label: "Düşük (< 65)" },
});

function readGeoJsonFeatures(ol, geojsonObj) {
  const format = new ol.format.GeoJSON();
  return format.readFeatures(geojsonObj, {
    dataProjection: "EPSG:4326",
    featureProjection: "EPSG:3857",
  });
}

function readGeoJsonGeometry(ol, geomObj) {
  const format = new ol.format.GeoJSON();
  return format.readGeometry(geomObj, {
    dataProjection: "EPSG:4326",
    featureProjection: "EPSG:3857",
  });
}

function getStatusAccent(status) {
  return (ISSUE_STATUSES[status] && ISSUE_STATUSES[status].accent) || "#2563EB";
}

export function createAnalysisLayerManager({
  campusMap,
  onSelectFeature,
  onInteractiveMapClick,
}) {
  const ol = window.ol;
  if (!ol || !campusMap) {
    throw new Error("Analiz katman yöneticisi başlatılamadı.");
  }

  const map = campusMap.map;
  const targetEl = map.getTargetElement();
  const overlapPicker = createOverlapPicker({ campusMap });

  // Varsayılan boş öğrenci issuesOverlay katmanını analiz merkezinde kapalı tut
  campusMap.setLayerVisible("issuesOverlay", false);

  let activeAnalysis = null;
  let interactivePickEnabled = false;
  let selectedKey = null;

  // 1) Isı haritası katmanı
  const heatmapSource = new ol.source.Vector();
  const heatmapLayer = new ol.layer.Heatmap({
    source: heatmapSource,
    blur: 18,
    radius: 14,
    gradient: HEATMAP_GRADIENT,
    weight: () => 1,
    zIndex: 32,
    visible: false,
  });

  // 2) Tematik poligon katmanı (100 m ızgara, bina analizi, tampon poligonları)
  const polygonSource = new ol.source.Vector();
  const polygonLayer = new ol.layer.Vector({
    source: polygonSource,
    zIndex: 34,
    visible: false,
  });

  // 3) Çizgi katmanı (benzer sorun çiftleri LineString; declutter etiket çakışmasını azaltır)
  const lineSource = new ol.source.Vector();
  const lineLayer = new ol.layer.Vector({
    source: lineSource,
    zIndex: 38,
    declutter: true,
    visible: false,
  });

  // 4) Nokta / merkez işaretçi katmanı (tampon merkezleri, benzer çift uçları, öncelik işaretçileri)
  const pointSource = new ol.source.Vector();
  const pointLayer = new ol.layer.Vector({
    source: pointSource,
    zIndex: 42,
    visible: false,
  });

  // 5) Etkileşimli tampon merkez hedef işaretçisi
  const pickMarkerSource = new ol.source.Vector();
  const pickMarkerLayer = new ol.layer.Vector({
    source: pickMarkerSource,
    zIndex: 46,
    visible: false,
    style: () => [
      new ol.style.Style({
        image: new ol.style.Circle({
          radius: 11,
          fill: new ol.style.Fill({ color: "rgba(37, 99, 235, 0.18)" }),
          stroke: new ol.style.Stroke({ color: "#1D4ED8", width: 2 }),
        }),
      }),
      new ol.style.Style({
        image: new ol.style.Circle({
          radius: 4.5,
          fill: new ol.style.Fill({ color: "#2563EB" }),
          stroke: new ol.style.Stroke({ color: "#FFFFFF", width: 2 }),
        }),
      }),
    ],
  });

  campusMap.registerOverlayLayer("analysisHeatmap", heatmapLayer);
  campusMap.registerOverlayLayer("analysisPolygons", polygonLayer);
  campusMap.registerOverlayLayer("analysisLines", lineLayer);
  campusMap.registerOverlayLayer("analysisPoints", pointLayer);
  campusMap.registerOverlayLayer("analysisPickMarker", pickMarkerLayer);

  // Stil fonksiyonları
  const gridStyleFn = (feature) => {
    const key = feature.get("selectKey");
    const isSel = selectedKey !== null && key === selectedKey;
    const level = feature.get("density_level") || "none";
    const total = Number(feature.get("total_issue_count")) || 0;

    let fillColor = "rgba(226, 232, 240, 0.15)";
    let strokeColor = "rgba(100, 116, 139, 0.35)";
    let strokeWidth = 0.8;

    if (level === "high") {
      fillColor = "rgba(185, 28, 28, 0.56)";
      strokeColor = "#7F1D1D";
      strokeWidth = 1.1;
    } else if (level === "medium") {
      fillColor = "rgba(249, 115, 22, 0.46)";
      strokeColor = "#9A3412";
      strokeWidth = 1.0;
    } else if (level === "low") {
      fillColor = "rgba(250, 204, 21, 0.42)";
      strokeColor = "#A16207";
      strokeWidth = 0.9;
    } else if (total > 0) {
      fillColor = "rgba(148, 163, 184, 0.32)";
      strokeColor = "#64748B";
      strokeWidth = 0.9;
    }

    return new ol.style.Style({
      zIndex: isSel ? 20 : total > 0 ? 5 : 1,
      fill: new ol.style.Fill({ color: fillColor }),
      stroke: new ol.style.Stroke({
        color: isSel ? "#142B49" : strokeColor,
        width: isSel ? 2.6 : strokeWidth,
      }),
    });
  };

  const buildingStyleFn = (feature) => {
    const key = feature.get("selectKey");
    const isSel = selectedKey !== null && key === selectedKey;
    const total = Number(feature.get("total_issue_count")) || 0;

    let fillColor = "rgba(226, 232, 240, 0.65)";
    let strokeColor = "#94A3B8";
    let strokeWidth = 0.9;

    if (total >= 4) {
      fillColor = "rgba(220, 38, 38, 0.84)";
      strokeColor = "#7F1D1D";
      strokeWidth = 1.3;
    } else if (total >= 2) {
      fillColor = "rgba(251, 146, 60, 0.82)";
      strokeColor = "#9A3412";
      strokeWidth = 1.2;
    } else if (total === 1) {
      fillColor = "rgba(253, 224, 71, 0.80)";
      strokeColor = "#A16207";
      strokeWidth = 1.1;
    }

    return new ol.style.Style({
      zIndex: isSel ? 25 : total > 0 ? 8 : 2,
      fill: new ol.style.Fill({ color: fillColor }),
      stroke: new ol.style.Stroke({
        color: isSel ? "#142B49" : strokeColor,
        width: isSel ? 2.8 : strokeWidth,
      }),
    });
  };

  const bufferPolygonStyleFn = (feature) => {
    const key = feature.get("selectKey");
    const isSel = selectedKey !== null && key === selectedKey;
    const clusterSize = Number(feature.get("cluster_size")) || 1;
    const isInteractive = Boolean(feature.get("isInteractiveBuffer"));

    const fillOpacity = isSel ? 0.34 : isInteractive ? 0.22 : clusterSize >= 2 ? 0.25 : 0.20;
    const strokeWidth = isSel ? 2.8 : isInteractive ? 2.2 : clusterSize >= 2 ? 2.2 : 1.6;
    const lineDash = isSel || isInteractive || clusterSize >= 2 ? undefined : [5, 3];

    return new ol.style.Style({
      zIndex: isSel ? 20 : clusterSize >= 2 ? 6 : 3,
      fill: new ol.style.Fill({ color: `rgba(96, 165, 250, ${fillOpacity})` }),
      stroke: new ol.style.Stroke({
        color: isSel ? "#142B49" : "#2563EB",
        width: strokeWidth,
        lineDash,
      }),
    });
  };

  const clusterLineStyleFn = (feature, resolution) => {
    const key = feature.get("selectKey");
    const isSel = selectedKey !== null && key === selectedKey;
    const hasSynth = Boolean(feature.get("has_synthetic"));
    const dist = feature.get("distance_m");

    // Mesafe etiketi bina etiketleriyle örtüşmeyi azaltmak için seçili çiftte her zaman,
    // seçili olmayan çiftlerde yalnızca yüksek yakınlaştırmada (ve başka seçim yokken) gösterilir.
    const showLabel =
      typeof dist === "number" &&
      (isSel || (selectedKey === null && Number.isFinite(resolution) && resolution <= 1.0));

    return new ol.style.Style({
      zIndex: isSel ? 55 : 10,
      stroke: new ol.style.Stroke({
        color: isSel ? "#142B49" : hasSynth ? "#D97706" : "#7C3AED",
        width: isSel ? 4.2 : 2.8,
        lineDash: hasSynth ? [6, 4] : undefined,
      }),
      text: showLabel
        ? new ol.style.Text({
            text: `${dist.toFixed(1)} m`,
            font: isSel ? "700 11px Inter, sans-serif" : "600 10.5px Inter, sans-serif",
            fill: new ol.style.Fill({ color: "#0F172A" }),
            stroke: new ol.style.Stroke({ color: "#FFFFFF", width: 3 }),
            backgroundFill: new ol.style.Fill({
              color: isSel ? "rgba(255, 255, 255, 0.96)" : "rgba(255, 255, 255, 0.88)",
            }),
            backgroundStroke: new ol.style.Stroke({
              color: isSel ? "#142B49" : "#94A3B8",
              width: isSel ? 1.2 : 0.9,
            }),
            padding: isSel ? [2, 6, 2, 6] : [1, 5, 1, 5],
            offsetY: -12,
            overflow: true,
          })
        : undefined,
    });
  };

  const pointStyleFn = (feature) => {
    const key = feature.get("selectKey");
    const isSel = selectedKey !== null && key === selectedKey;
    const kind = feature.get("pointKind") || "status";

    let fillColor = "#2563EB";
    let radius = 7;

    if (kind === "priority") {
      const level = feature.get("priority_level") || "low";
      const meta = PRIORITY_PALETTE[level] || PRIORITY_PALETTE.low;
      fillColor = meta.fill;
      radius = isSel ? meta.radius + 2 : meta.radius;
    } else {
      fillColor = getStatusAccent(feature.get("status"));
      radius = isSel ? 9 : 7;
    }

    const styles = [];
    if (isSel) {
      styles.push(
        new ol.style.Style({
          zIndex: 49,
          image: new ol.style.Circle({
            radius: radius + 6,
            fill: new ol.style.Fill({ color: "rgba(20, 43, 73, 0.22)" }),
            stroke: new ol.style.Stroke({ color: "#142B49", width: 2 }),
          }),
        })
      );
    }

    styles.push(
      new ol.style.Style({
        zIndex: isSel ? 50 : 20,
        image: new ol.style.Circle({
          radius,
          fill: new ol.style.Fill({ color: fillColor }),
          stroke: new ol.style.Stroke({ color: "#FFFFFF", width: 2 }),
        }),
      })
    );
    return styles;
  };

  pointLayer.setStyle(pointStyleFn);
  lineLayer.setStyle(clusterLineStyleFn);

  const clearAll = () => {
    overlapPicker.close();
    selectedKey = null;
    heatmapSource.clear();
    polygonSource.clear();
    lineSource.clear();
    pointSource.clear();
    pickMarkerSource.clear();

    heatmapLayer.setVisible(false);
    polygonLayer.setVisible(false);
    lineLayer.setVisible(false);
    pointLayer.setVisible(false);
    pickMarkerLayer.setVisible(false);
  };

  const setInteractivePickMode = (enabled) => {
    interactivePickEnabled = Boolean(enabled);
    if (targetEl) {
      targetEl.style.cursor = interactivePickEnabled ? "crosshair" : "";
    }
  };

  const setInteractiveCenter = (lon, lat) => {
    pickMarkerSource.clear();
    if (!Number.isFinite(lon) || !Number.isFinite(lat)) {
      pickMarkerLayer.setVisible(false);
      return;
    }
    const coord = ol.proj.fromLonLat([lon, lat]);
    pickMarkerSource.addFeature(new ol.Feature({ geometry: new ol.geom.Point(coord) }));
    pickMarkerLayer.setVisible(true);
  };

  const setSelectedKey = (key) => {
    selectedKey = key === undefined ? null : key;
    polygonLayer.changed();
    lineLayer.changed();
    pointLayer.changed();
  };

  const renderHeatmap = (featureCollection) => {
    clearAll();
    activeAnalysis = "heatmap";
    if (featureCollection && Array.isArray(featureCollection.features) && featureCollection.features.length > 0) {
      const feats = readGeoJsonFeatures(ol, featureCollection);
      heatmapSource.addFeatures(feats);
    }
    heatmapLayer.setVisible(true);
  };

  const renderDensityGrid = (featureCollection) => {
    clearAll();
    activeAnalysis = "grid";
    polygonLayer.setStyle(gridStyleFn);
    if (featureCollection && Array.isArray(featureCollection.features) && featureCollection.features.length > 0) {
      const feats = readGeoJsonFeatures(ol, featureCollection);
      feats.forEach((f) => {
        const cid = f.get("cell_id");
        f.set("selectKey", `cell:${cid}`);
        f.set("selectionType", "grid_cell");
      });
      polygonSource.addFeatures(feats);
    }
    polygonLayer.setVisible(true);
  };

  const renderBuildingStats = (featureCollection) => {
    clearAll();
    activeAnalysis = "buildings";
    polygonLayer.setStyle(buildingStyleFn);
    if (featureCollection && Array.isArray(featureCollection.features) && featureCollection.features.length > 0) {
      const feats = readGeoJsonFeatures(ol, featureCollection);
      feats.forEach((f) => {
        const bid = f.get("building_id");
        f.set("selectKey", `building:${bid}`);
        f.set("selectionType", "building");
      });
      polygonSource.addFeatures(feats);
    }
    polygonLayer.setVisible(true);
  };

  const renderPresetBuffers = (featureCollection) => {
    clearAll();
    activeAnalysis = "buffer_preset";
    polygonLayer.setStyle(bufferPolygonStyleFn);
    if (featureCollection && Array.isArray(featureCollection.features) && featureCollection.features.length > 0) {
      const polyFeats = readGeoJsonFeatures(ol, featureCollection);
      const ptFeats = [];
      polyFeats.forEach((f) => {
        const id = f.get("issue_id");
        const key = `buffer:${id}`;
        f.set("selectKey", key);
        f.set("selectionType", "buffer_preset");
        const center = f.get("center");
        if (center && Number.isFinite(Number(center.lon)) && Number.isFinite(Number(center.lat))) {
          const pt = new ol.Feature({
            geometry: new ol.geom.Point(ol.proj.fromLonLat([Number(center.lon), Number(center.lat)])),
            selectKey: key,
            selectionType: "buffer_preset",
            pointKind: "status",
            status: f.get("status"),
            payload: f.getProperties(),
          });
          ptFeats.push(pt);
        }
      });
      polygonSource.addFeatures(polyFeats);
      pointSource.addFeatures(ptFeats);
    }
    polygonLayer.setVisible(true);
    pointLayer.setVisible(true);
  };

  const renderInteractiveBuffer = (data) => {
    clearAll();
    activeAnalysis = "buffer_interactive";
    polygonLayer.setStyle(bufferPolygonStyleFn);
    if (data && data.center) {
      setInteractiveCenter(Number(data.center.lon), Number(data.center.lat));
    }
    if (data && data.buffer_geometry) {
      const geom = readGeoJsonGeometry(ol, data.buffer_geometry);
      const polyFeat = new ol.Feature({
        geometry: geom,
        isInteractiveBuffer: true,
        selectKey: "interactive:buffer",
        selectionType: "buffer_interactive_area",
      });
      polygonSource.addFeature(polyFeat);
      polygonLayer.setVisible(true);
    }
    if (data && Array.isArray(data.issues) && data.issues.length > 0) {
      const pts = [];
      data.issues.forEach((it) => {
        if (!it.location) return;
        const lon = Number(it.location.lon);
        const lat = Number(it.location.lat);
        if (!Number.isFinite(lon) || !Number.isFinite(lat)) return;
        pts.push(
          new ol.Feature({
            geometry: new ol.geom.Point(ol.proj.fromLonLat([lon, lat])),
            selectKey: `ibuf_issue:${it.issue_id}`,
            selectionType: "buffer_interactive_issue",
            pointKind: "status",
            status: it.status,
            payload: it,
          })
        );
      });
      pointSource.addFeatures(pts);
      pointLayer.setVisible(true);
    }
  };

  const renderClusters = (pairs) => {
    clearAll();
    activeAnalysis = "clusters";
    const lineFeats = [];
    const endpointMap = new Map();

    if (Array.isArray(pairs)) {
      pairs.forEach((pair) => {
        const key = `pair:${pair.issue_id_1}_${pair.issue_id_2}`;
        if (pair.geometry) {
          const lineFeat = new ol.Feature({
            geometry: readGeoJsonGeometry(ol, pair.geometry),
            selectKey: key,
            selectionType: "cluster_pair",
            distance_m: Number(pair.distance_m),
            has_synthetic: Boolean(pair.has_synthetic),
            payload: pair,
          });
          lineFeats.push(lineFeat);
        }

        [
          { id: pair.issue_id_1, status: pair.status_1, loc: pair.location_1, title: pair.title_1 },
          { id: pair.issue_id_2, status: pair.status_2, loc: pair.location_2, title: pair.title_2 },
        ].forEach((end) => {
          if (!end.loc || endpointMap.has(end.id)) return;
          const lon = Number(end.loc.lon);
          const lat = Number(end.loc.lat);
          if (!Number.isFinite(lon) || !Number.isFinite(lat)) return;
          endpointMap.set(
            end.id,
            new ol.Feature({
              geometry: new ol.geom.Point(ol.proj.fromLonLat([lon, lat])),
              selectKey: key,
              selectionType: "cluster_pair",
              pointKind: "status",
              status: end.status,
              payload: pair,
            })
          );
        });
      });
    }

    if (lineFeats.length > 0) lineSource.addFeatures(lineFeats);
    if (endpointMap.size > 0) pointSource.addFeatures(Array.from(endpointMap.values()));
    lineLayer.setVisible(true);
    pointLayer.setVisible(true);
  };

  const renderPriority = (items) => {
    clearAll();
    activeAnalysis = "priority";
    if (Array.isArray(items) && items.length > 0) {
      const feats = [];
      items.forEach((item) => {
        if (!item.location) return;
        const lon = Number(item.location.lon);
        const lat = Number(item.location.lat);
        if (!Number.isFinite(lon) || !Number.isFinite(lat)) return;
        feats.push(
          new ol.Feature({
            geometry: new ol.geom.Point(ol.proj.fromLonLat([lon, lat])),
            selectKey: `priority:${item.issue_id}`,
            selectionType: "priority_item",
            pointKind: "priority",
            priority_level: item.priority_level,
            payload: item,
          })
        );
      });
      pointSource.addFeatures(feats);
    }
    pointLayer.setVisible(true);
  };

  const focusLonLat = (lon, lat, minZoom = 17.3) => {
    if (!Number.isFinite(lon) || !Number.isFinite(lat)) return;
    const currentZoom = campusMap.view.getZoom() || 16;
    campusMap.view.animate({
      center: ol.proj.fromLonLat([lon, lat]),
      zoom: Math.max(currentZoom, minZoom),
      duration: prefersReducedMotion() ? 0 : 240,
    });
  };

  const selectableLayers = new Set([pointLayer, lineLayer, polygonLayer]);

  const toPickerItem = (feature) => {
    const selType = feature.get("selectionType");
    const key = feature.get("selectKey");
    const payload = feature.get("payload") || feature.getProperties();

    const triggerPick = () => {
      setSelectedKey(key);
      if (typeof onSelectFeature === "function") {
        onSelectFeature(selType, payload);
      }
    };

    if (selType === "priority_item") {
      return {
        idLabel: `#${payload.issue_id}`,
        title: String(payload.title || ""),
        status: payload.status,
        categoryName: payload.category_name || payload.category_code || "",
        categoryColor: payload.color_hex || "",
        extraBadgeText: `Skor ${Number(payload.priority_score || 0).toFixed(1)}`,
        onSelect: triggerPick,
      };
    }
    if (selType === "buffer_preset") {
      return {
        idLabel: `#${payload.issue_id}`,
        title: String(payload.title || ""),
        status: payload.status,
        categoryName: payload.category_name || payload.category_code || "",
        extraBadgeText: `cluster: ${Number(payload.cluster_size) || 1}`,
        onSelect: triggerPick,
      };
    }
    if (selType === "buffer_interactive_issue") {
      return {
        idLabel: `#${payload.issue_id}`,
        title: String(payload.title || ""),
        status: payload.status,
        categoryName: payload.category_name || payload.category_code || "",
        extraBadgeText: `${Number(payload.distance_m || 0).toFixed(1)} m`,
        onSelect: triggerPick,
      };
    }
    if (selType === "cluster_pair") {
      return {
        idLabel: `#${payload.issue_id_1} ↔ #${payload.issue_id_2}`,
        title: `${payload.title_1 || ""} / ${payload.title_2 || ""}`,
        categoryName: payload.category_name || payload.category_code || "",
        extraBadgeText: `${Number(payload.distance_m || 0).toFixed(1)} m`,
        onSelect: triggerPick,
      };
    }
    return null;
  };

  const collectPointHits = (pixel, allowedTypes = null) => {
    const hitsByKey = new Map();
    if (!pointLayer.getVisible()) return [];

    map.forEachFeatureAtPixel(
      pixel,
      (f) => {
        const st = f.get("selectionType");
        if (!st) return false;
        if (allowedTypes && !allowedTypes.has(st)) return false;
        const key = f.get("selectKey");
        if (key && !hitsByKey.has(key)) {
          hitsByKey.set(key, f);
        }
        return false;
      },
      { layerFilter: (l) => l === pointLayer, hitTolerance: 10 }
    );

    // Aynı veya çok yakın pikseldeki diğer analiz noktalarını da dahil et
    if (hitsByKey.size > 0) {
      const anchor = Array.from(hitsByKey.values())[0];
      const anchorPx = map.getPixelFromCoordinate(anchor.getGeometry().getCoordinates());
      if (Array.isArray(anchorPx)) {
        const maxDistSq = OVERLAP_PIXEL_RADIUS * OVERLAP_PIXEL_RADIUS;
        pointSource.getFeatures().forEach((f) => {
          const st = f.get("selectionType");
          if (!st || (allowedTypes && !allowedTypes.has(st))) return;
          const key = f.get("selectKey");
          if (!key || hitsByKey.has(key)) return;
          const fpx = map.getPixelFromCoordinate(f.getGeometry().getCoordinates());
          if (!Array.isArray(fpx)) return;
          const dx = fpx[0] - anchorPx[0];
          const dy = fpx[1] - anchorPx[1];
          if (dx * dx + dy * dy <= maxDistSq) {
            hitsByKey.set(key, f);
          }
        });
      }
    }

    return Array.from(hitsByKey.values());
  };

  const handleSingleClick = (evt) => {
    if (interactivePickEnabled) {
      const pointHits = collectPointHits(evt.pixel, new Set(["buffer_interactive_issue"]));
      if (pointHits.length === 1 && typeof onSelectFeature === "function") {
        overlapPicker.close();
        const f = pointHits[0];
        setSelectedKey(f.get("selectKey"));
        onSelectFeature(f.get("selectionType"), f.get("payload") || f.getProperties());
        return;
      }
      if (pointHits.length >= 2) {
        overlapPicker.open({
          pixel: evt.pixel,
          title: `Bu konumda ${pointHits.length} bildirim`,
          items: pointHits.map(toPickerItem).filter(Boolean),
        });
        return;
      }

      overlapPicker.close();
      const [lon, lat] = ol.proj.toLonLat(evt.coordinate);
      setInteractiveCenter(lon, lat);
      if (typeof onInteractiveMapClick === "function") {
        onInteractiveMapClick({ lon: Number(lon.toFixed(6)), lat: Number(lat.toFixed(6)) });
      }
      return;
    }

    // Önce örtüşebilecek nokta işaretçilerini kontrol et
    const pointHits = collectPointHits(evt.pixel);
    if (pointHits.length >= 2) {
      const pickerItems = pointHits.map(toPickerItem).filter(Boolean);
      if (pickerItems.length >= 2) {
        overlapPicker.open({
          pixel: evt.pixel,
          title: `Bu konumda ${pickerItems.length} kayıt`,
          items: pickerItems,
        });
        return;
      }
    }

    overlapPicker.close();
    if (pointHits.length === 1 && typeof onSelectFeature === "function") {
      const f = pointHits[0];
      setSelectedKey(f.get("selectKey"));
      onSelectFeature(f.get("selectionType"), f.get("payload") || f.getProperties());
      return;
    }

    // Çizgi veya poligon seçimi
    const polyLineHits = new Map();
    map.forEachFeatureAtPixel(
      evt.pixel,
      (feature) => {
        const st = feature.get("selectionType");
        const key = feature.get("selectKey");
        if (st && key && !polyLineHits.has(key)) {
          polyLineHits.set(key, feature);
        }
        return false;
      },
      {
        layerFilter: (layer) =>
          (layer === lineLayer || layer === polygonLayer) && layer.getVisible(),
        hitTolerance: 8,
      }
    );

    const hitList = Array.from(polyLineHits.values());
    if (hitList.length >= 2 && (activeAnalysis === "clusters" || activeAnalysis === "buffer_preset")) {
      const pickerItems = hitList.map(toPickerItem).filter(Boolean);
      if (pickerItems.length >= 2) {
        overlapPicker.open({
          pixel: evt.pixel,
          title: `Bu konumda ${pickerItems.length} kayıt`,
          items: pickerItems,
        });
        return;
      }
    }

    if (hitList.length >= 1 && typeof onSelectFeature === "function") {
      const hit = hitList[0];
      setSelectedKey(hit.get("selectKey"));
      onSelectFeature(hit.get("selectionType"), hit.get("payload") || hit.getProperties());
    }
  };

  const handlePointerMove = (evt) => {
    if (evt.dragging || !targetEl) return;
    if (interactivePickEnabled) {
      targetEl.style.cursor = "crosshair";
      return;
    }
    const hasHit = map.hasFeatureAtPixel(evt.pixel, {
      layerFilter: (layer) => selectableLayers.has(layer) && layer.getVisible(),
      hitTolerance: 6,
    });
    targetEl.style.cursor = hasHit ? "pointer" : "";
  };

  map.on("singleclick", handleSingleClick);
  map.on("pointermove", handlePointerMove);

  return {
    clearAll,
    setSelectedKey,
    setInteractivePickMode,
    setInteractiveCenter,
    renderHeatmap,
    renderDensityGrid,
    renderBuildingStats,
    renderPresetBuffers,
    renderInteractiveBuffer,
    renderClusters,
    renderPriority,
    focusLonLat,
    getActiveAnalysis: () => activeAnalysis,
    getCounts: () => ({
      heatmap: heatmapSource.getFeatures().length,
      polygons: polygonSource.getFeatures().length,
      lines: lineSource.getFeatures().length,
      points: pointSource.getFeatures().length,
    }),
    closeOverlapPicker: () => overlapPicker.close(),
    isOverlapPickerOpen: () => overlapPicker.isOpen(),
    destroy: () => {
      overlapPicker.destroy();
      map.un("singleclick", handleSingleClick);
      map.un("pointermove", handlePointerMove);
    },
  };
}
