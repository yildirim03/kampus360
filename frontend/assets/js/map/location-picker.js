/**
 * Kampüs360 — Harita Konum Seçimi, Jeodezik 30 m Tampon Görselleştirmesi ve İşaretçi Modülü
 *
 * Metrik İlke:
 *   Web Mercator (EPSG:3857) birimleri enlem bozulması içerdiğinden 30 metre tampon
 *   çemberi doğrudan 30 Mercator birimi olarak ÇİZİLMEZ. OpenLayers'ın küresel jeodezik
 *   `ol.geom.Polygon.circular([lon, lat], 30, 64)` fonksiyonu ile gerçek 30 metre çember
 *   üretilip EPSG:3857'ye dönüştürülür. Kesin mesafe doğrulaması daima PostGIS sunucu
 *   yanıtına (/api/issues/nearby) dayanır.
 */

import { ISSUE_STATUSES } from "../core/constants.js";

export function createLocationPicker({ campusMap, onPick }) {
  const ol = window.ol;
  if (!ol || !campusMap) {
    throw new Error("Harita konum seçici başlatılamadı.");
  }

  const map = campusMap.map;
  const targetEl = map.getTargetElement();

  const pickerSource = new ol.source.Vector();
  const pickerLayer = new ol.layer.Vector({
    source: pickerSource,
    zIndex: 55,
    properties: {
      id: "locationPicker",
      title: "Seçilen Sorun Konumu",
      group: "interaction",
    },
  });
  campusMap.registerOverlayLayer("locationPicker", pickerLayer);

  let isPicking = false;
  let currentPointFeature = null;
  let currentBufferFeature = null;
  let currentLonLat = null;
  let currentValidity = "pending";

  const makePointStyle = (validity) => {
    const fillHex =
      validity === "invalid"
        ? "#B91C1C"
        : validity === "valid"
          ? "#142B49"
          : "#2563EB";
    const ringHex =
      validity === "invalid"
        ? "rgba(185, 28, 28, 0.22)"
        : "rgba(37, 99, 235, 0.24)";

    return [
      new ol.style.Style({
        image: new ol.style.Circle({
          radius: 14,
          fill: new ol.style.Fill({ color: ringHex }),
        }),
      }),
      new ol.style.Style({
        image: new ol.style.Circle({
          radius: 8,
          fill: new ol.style.Fill({ color: fillHex }),
          stroke: new ol.style.Stroke({ color: "#FFFFFF", width: 3 }),
        }),
      }),
    ];
  };

  const bufferStyle = new ol.style.Style({
    fill: new ol.style.Fill({ color: "rgba(37, 99, 235, 0.11)" }),
    stroke: new ol.style.Stroke({
      color: "#1D4ED8",
      width: 2,
      lineDash: [6, 4],
    }),
  });

  const renderSelection = (lon, lat, validity = "pending") => {
    currentLonLat = [lon, lat];
    currentValidity = validity;
    pickerSource.clear();

    const coord3857 = ol.proj.fromLonLat([lon, lat]);

    // Yalnızca geçerli veya kontrol edilen konumda gerçek jeodezik 30 m rehber halka çiz
    if (validity !== "invalid") {
      const geodesic30m = ol.geom.Polygon.circular([lon, lat], 30, 64).transform(
        "EPSG:4326",
        "EPSG:3857"
      );
      currentBufferFeature = new ol.Feature({
        geometry: geodesic30m,
        kind: "buffer_30m",
      });
      currentBufferFeature.setStyle(bufferStyle);
      pickerSource.addFeature(currentBufferFeature);
    } else {
      currentBufferFeature = null;
    }

    currentPointFeature = new ol.Feature({
      geometry: new ol.geom.Point(coord3857),
      kind: "selected_point",
    });
    currentPointFeature.setStyle(makePointStyle(validity));
    pickerSource.addFeature(currentPointFeature);
  };

  const handleMapClick = (evt) => {
    if (!isPicking) return;
    // OpenLayers EPSG:3857 -> EPSG:4326 [lon, lat] dönüşümü
    const [rawLon, rawLat] = ol.proj.toLonLat(evt.coordinate);
    const lon = Number(rawLon.toFixed(6));
    const lat = Number(rawLat.toFixed(6));

    renderSelection(lon, lat, "pending");
    if (typeof onPick === "function") {
      onPick({ lon, lat, coordinate3857: evt.coordinate });
    }
  };

  map.on("singleclick", handleMapClick);

  const setPicking = (active) => {
    isPicking = Boolean(active);
    if (targetEl) {
      targetEl.classList.toggle("is-picking-location", isPicking);
    }
  };

  const setValidity = (validity) => {
    if (!currentLonLat) return;
    if (validity === currentValidity && currentPointFeature) return;
    renderSelection(currentLonLat[0], currentLonLat[1], validity);
  };

  const clearSelection = () => {
    currentLonLat = null;
    currentPointFeature = null;
    currentBufferFeature = null;
    currentValidity = "pending";
    pickerSource.clear();
  };

  const showCreatedIssue = (issue) => {
    if (!issue || !issue.location) return;
    const overlay = campusMap.getIssuesOverlayLayer();
    if (!overlay) return;
    const source = overlay.getSource();
    if (!source) return;

    const lon = Number(issue.location.lon);
    const lat = Number(issue.location.lat);
    if (Number.isNaN(lon) || Number.isNaN(lat)) return;

    const statusMeta = ISSUE_STATUSES[issue.status] || ISSUE_STATUSES.open;
    const coord3857 = ol.proj.fromLonLat([lon, lat]);
    const feat = new ol.Feature({
      geometry: new ol.geom.Point(coord3857),
      issueId: issue.id,
      title: issue.title,
      status: issue.status,
    });
    feat.setStyle([
      new ol.style.Style({
        image: new ol.style.Circle({
          radius: 13,
          fill: new ol.style.Fill({ color: "rgba(37, 99, 235, 0.22)" }),
        }),
      }),
      new ol.style.Style({
        image: new ol.style.Circle({
          radius: 8,
          fill: new ol.style.Fill({ color: statusMeta.accent }),
          stroke: new ol.style.Stroke({ color: "#FFFFFF", width: 2.5 }),
        }),
      }),
    ]);

    source.addFeature(feat);
    campusMap.view.animate({
      center: coord3857,
      zoom: Math.max(campusMap.view.getZoom() || 16, 17),
      duration: 320,
    });
  };

  return {
    startPicking: () => setPicking(true),
    stopPicking: () => setPicking(false),
    isPicking: () => isPicking,
    setValidity,
    clearSelection,
    getSelection: () =>
      currentLonLat ? { lon: currentLonLat[0], lat: currentLonLat[1] } : null,
    showCreatedIssue,
    destroy: () => {
      setPicking(false);
      map.un("singleclick", handleMapClick);
      clearSelection();
    },
  };
}
