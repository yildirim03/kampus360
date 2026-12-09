/**
 * Kampüs360 — İnteraktif Mekânsal Analiz Merkezi (/yonetim/analiz)
 * Aşama 6.5.2: 6 mekânsal analiz ailesi, kapsam-doğru R-08 GeoJSON API entegrasyonu,
 * sentetik veri kontrolü, etkileşimli metrik tampon analizi ve ortak bildirim detayı.
 */

import { initShell } from "./shell.js";
import { apiRequest } from "../core/api.js";
import { getCachedSession } from "../core/auth.js";
import {
  createIcon,
  createStatusBadge,
  el,
  formatDateTr,
  renderAlert,
  showToast,
} from "../components/ui.js";
import { createIssueDetailPanel } from "../components/issue-detail.js";
import { fetchCampusConfig } from "../map/campus-config.js";
import { createCampusMap } from "../map/campus-map.js";
import { mountLayerPanel } from "../map/layer-panel.js";
import { createAnalysisLayerManager } from "../map/analysis-layers.js";

const ANALYSIS_META = Object.freeze({
  heatmap: {
    title: "Isı Haritası (Göreli Yoğunluk)",
    desc:
      "Sorun bildirimlerinin kampüs genelindeki göreli görsel yoğunluğunu gösterir. " +
      "Varsayılan olarak her bildirim eşit ağırlığa sahiptir; metrekare başına kesin yoğunluk veya istatistiksel risk hesabı değildir.",
  },
  grid: {
    title: "100 m × 100 m Metrik Yoğunluk Izgarası",
    desc:
      "PostGIS EPSG:32636 üzerinde oluşturulan ve kampüs sınırına göre kırpılan 100 m hücrelerde toplam ve aktif bildirim yoğunluğunu gösterir. " +
      "Sınır kenarındaki kırpılmış hücreler tam 10.000 m² alan kaplamaz.",
  },
  buildings: {
    title: "Bina Bazlı Tematik Analiz",
    desc:
      "Kampüs binalarını eşleşen toplam bildirim sayısına göre tematik olarak renklendirir. " +
      "Açık alanlarda bir binayla eşleşmeyen bildirimler bina toplamlarına dahil değildir.",
  },
  buffer: {
    title: "Tampon Bölge Analizi (EPSG:32636 Metrik)",
    desc:
      "Hazır 30 m modunda yalnızca aktif bildirimlerin (open/in_review/planned) tampon poligonları ve merkez dahil cluster_size değeri çizilir. " +
      "Etkileşimli modda seçilen nokta çevresinde 5–300 m yarıçap içindeki tüm durumlar analiz edilir.",
  },
  clusters: {
    title: "Yakın Benzer Sorun Çiftleri (≤ 30 m)",
    desc:
      "Aynı kategoride ve PostGIS geography mesafesi en fazla 30 m olan aktif bildirim çiftlerini gösterir (A-B / B-A tekrarı üretilmez). " +
      "Bir bildirim birden fazla çiftte yer alabilir; çift sayısı ile benzersiz bildirim sayısı ayrıdır.",
  },
  priority: {
    title: "Bakım Önceliği Haritası (Akademik Karar Destek)",
    desc:
      "Yalnızca aktif bildirimler (open/in_review/planned) için açıklanabilir bakım önceliği skorunu haritada gösterir. " +
      "Resmî üniversite bakım önceliği, otomatik iş emri veya kesin güvenlik riski değerlendirmesi değildir.",
  },
});

const DENSITY_LABELS = Object.freeze({
  high: "Yüksek (≥ 4 aktif)",
  medium: "Orta (2–3 aktif)",
  low: "Düşük (1 aktif)",
  none: "Aktif sorun yok",
});

const PRIORITY_LABELS = Object.freeze({
  high: "Yüksek Öncelik (≥ 110)",
  medium: "Orta Öncelik (65 ≤ skor < 110)",
  low: "Düşük Öncelik (< 65)",
});

function readInitialUrlState() {
  const params = new URLSearchParams(window.location.search);
  const rawType = (params.get("analysis") || params.get("analiz") || "heatmap")
    .trim()
    .toLowerCase();
  const rawSynth = (params.get("include_synthetic") || "").trim().toLowerCase();
  const rawIssueId = (params.get("issue_id") || "").trim();
  let targetIssueId = null;
  let invalidIssueId = false;
  if (rawIssueId) {
    if (/^[1-9]\d*$/.test(rawIssueId)) {
      const parsed = Number(rawIssueId);
      if (Number.isSafeInteger(parsed) && parsed > 0) {
        targetIssueId = parsed;
      } else {
        invalidIssueId = true;
      }
    } else {
      invalidIssueId = true;
    }
  }
  return {
    type: ANALYSIS_META[rawType] ? rawType : "heatmap",
    includeSynthetic: rawSynth === "1" || rawSynth === "true" || rawSynth === "yes",
    targetIssueId,
    invalidIssueId,
  };
}

function formatBuildingLabel(name, id) {
  const trimmed = typeof name === "string" ? name.trim() : "";
  if (trimmed) return trimmed;
  return id ? `İsimsiz OSM binası (#${id})` : "Kampüs açık alanı";
}

function createMetricRow(label, value) {
  return el("div", { className: "analysis-metric-row" }, [
    el("span", { className: "analysis-metric-label", text: label }),
    el("strong", { className: "analysis-metric-val", text: String(value) }),
  ]);
}

function buildExportFeatureCollection(analysisType, payload, scope) {
  if (!payload) return null;

  if (
    analysisType === "heatmap" ||
    analysisType === "grid" ||
    analysisType === "buildings" ||
    analysisType === "buffer_preset"
  ) {
    const features = Array.isArray(payload.features) ? payload.features : [];
    return {
      type: "FeatureCollection",
      analysis: analysisType,
      scope,
      count: features.length,
      features,
    };
  }

  if (analysisType === "buffer_interactive") {
    const features = [];
    if (payload.buffer_geometry) {
      features.push({
        type: "Feature",
        geometry: payload.buffer_geometry,
        properties: {
          feature_kind: "buffer_area",
          radius_m: Number(payload.radius_m),
          area_m2: Number(payload.area_m2 || 0),
          in_campus: Boolean(payload.in_campus),
          issue_count: Number(payload.count || 0),
        },
      });
    }
    if (Array.isArray(payload.issues)) {
      payload.issues.forEach((it) => {
        if (!it.location) return;
        features.push({
          type: "Feature",
          id: Number(it.issue_id),
          geometry: {
            type: "Point",
            coordinates: [Number(it.location.lon), Number(it.location.lat)],
          },
          properties: {
            feature_kind: "issue_in_buffer",
            issue_id: Number(it.issue_id),
            title: it.title,
            category_code: it.category_code,
            category_name: it.category_name,
            status: it.status,
            distance_m: Number(it.distance_m),
            support_count: Number(it.support_count || 0),
            is_synthetic: Boolean(it.is_synthetic),
          },
        });
      });
    }
    return {
      type: "FeatureCollection",
      analysis: "buffer_interactive",
      scope,
      count: features.length,
      features,
    };
  }

  if (analysisType === "clusters") {
    const pairs = Array.isArray(payload) ? payload : [];
    const features = pairs
      .filter((p) => p && p.geometry)
      .map((p) => ({
        type: "Feature",
        geometry: p.geometry,
        properties: {
          issue_id_1: Number(p.issue_id_1),
          issue_id_2: Number(p.issue_id_2),
          category_code: p.category_code,
          category_name: p.category_name,
          distance_m: Number(p.distance_m),
          has_synthetic: Boolean(p.has_synthetic),
        },
      }));
    return {
      type: "FeatureCollection",
      analysis: "clusters",
      scope,
      count: features.length,
      features,
    };
  }

  if (analysisType === "priority") {
    const items = Array.isArray(payload) ? payload : [];
    const features = items
      .filter((it) => it && it.location)
      .map((it) => ({
        type: "Feature",
        id: Number(it.issue_id),
        geometry: {
          type: "Point",
          coordinates: [Number(it.location.lon), Number(it.location.lat)],
        },
        properties: {
          issue_id: Number(it.issue_id),
          title: it.title,
          category_code: it.category_code,
          category_name: it.category_name,
          status: it.status,
          priority_score: Number(it.priority_score),
          priority_level: it.priority_level,
          support_count: Number(it.support_count || 0),
          nearby_open_count: Number(it.nearby_open_count || 0),
          open_days: Number(it.open_days || 0),
          score_breakdown: it.score_breakdown || null,
          is_synthetic: Boolean(it.is_synthetic),
        },
      }));
    return {
      type: "FeatureCollection",
      analysis: "priority",
      scope,
      count: features.length,
      features,
    };
  }

  return null;
}

function createLegendSwatch({ bg, border = "", dashed = false, circle = false }) {
  const styles = [];
  if (bg) styles.push(`background-color: ${bg}`);
  if (border) styles.push(`border: 1.5px ${dashed ? "dashed" : "solid"} ${border}`);
  if (circle) styles.push("border-radius: 50%");
  return el("span", {
    className: "analysis-legend-swatch",
    style: styles.join("; "),
    "aria-hidden": "true",
  });
}

async function initAdminAnalysisPage() {
  const session = await initShell();
  if (!session || !session.authenticated || !session.user || session.user.role !== "admin") {
    return;
  }

  const syntheticToggleBtn = document.getElementById("admin-synthetic-toggle");
  const syntheticLabelEl = document.getElementById("admin-synthetic-label");
  const syntheticBannerEl = document.getElementById("admin-synthetic-banner");
  const workspaceEl = document.getElementById("analysis-workspace");
  const panelToggleBtn = document.getElementById("analysis-panel-toggle");
  const panelExpandBtn = document.getElementById("analysis-panel-expand");

  const radioInputs = document.querySelectorAll('input[name="analysis"]');
  const descEl = document.getElementById("analysis-description");
  const paramsEl = document.getElementById("analysis-params");
  const feedbackEl = document.getElementById("analysis-feedback");
  const summaryEl = document.getElementById("analysis-summary");
  const exportGeoJsonBtn = document.getElementById("analysis-export-geojson");
  const selectionSectionEl = document.getElementById("analysis-selection-section");
  const selectionEl = document.getElementById("analysis-selection");
  const clearSelectionBtn = document.getElementById("analysis-clear-selection");

  const mapEl = document.getElementById("analysis-campus-map");
  const pickBannerEl = document.getElementById("analysis-pick-banner");
  const pickTextEl = document.getElementById("analysis-pick-text");
  const mapLoadingEl = document.getElementById("analysis-map-loading");
  const dataLoadingEl = document.getElementById("analysis-data-loading");
  const osmOfflineEl = document.getElementById("analysis-osm-offline");
  const wmsErrorEl = document.getElementById("analysis-wms-error");
  const wmsErrorTextEl = document.getElementById("analysis-wms-error-text");
  const wmsRetryBtn = document.getElementById("analysis-wms-retry");
  const layersBtn = document.getElementById("analysis-btn-layers");
  const zoomInBtn = document.getElementById("analysis-btn-zoom-in");
  const zoomOutBtn = document.getElementById("analysis-btn-zoom-out");
  const resetBtn = document.getElementById("analysis-btn-reset");
  const layerPanelEl = document.getElementById("analysis-layer-panel");
  const scaleTargetEl = document.getElementById("analysis-map-scale");
  const legendEl = document.getElementById("analysis-legend");

  const drawerEl = document.getElementById("analysis-detail-drawer");
  const drawerBackdropEl = document.getElementById("analysis-drawer-backdrop");

  const initial = readInitialUrlState();
  const state = {
    analysis: initial.type,
    includeSynthetic: initial.includeSynthetic,
    pendingIssueId: initial.targetIssueId,
    invalidIssueId: initial.invalidIssueId,
    categories: [],
    categoryNameByCode: new Map(),
    userBuildingsLayerVisible: true,
    // Analiz parametreleri
    heatmapStatus: "all",
    heatmapCategory: "",
    gridOnlyNonEmpty: false,
    buildingsOnlyWithIssues: false,
    bufferMode: "preset", // "preset" | "interactive"
    bufferCategory: "",
    bufferMinCluster: 1,
    interactiveCenter: null, // { lon, lat }
    interactiveRadius: 30,
  };

  let campusMap = null;
  let layerPanelApi = null;
  let analysisLayers = null;
  let detailPanel = null;
  let reqSeq = 0;
  let activeAbort = null;
  let lastExportGeoJson = null;

  const setExportGeoJson = (fc) => {
    lastExportGeoJson = fc;
    if (exportGeoJsonBtn) {
      const hasFeatures = Boolean(fc && Array.isArray(fc.features) && fc.features.length > 0);
      exportGeoJsonBtn.disabled = !hasFeatures;
    }
  };

  const syncUrl = () => {
    const q = new URLSearchParams();
    if (state.analysis !== "heatmap") q.set("analysis", state.analysis);
    if (state.includeSynthetic) q.set("include_synthetic", "true");
    if (state.analysis === "priority" && state.pendingIssueId) {
      q.set("issue_id", String(state.pendingIssueId));
    }
    const qs = q.toString();
    window.history.replaceState({}, "", qs ? `${window.location.pathname}?${qs}` : window.location.pathname);
  };

  const syncSyntheticUi = () => {
    if (syntheticToggleBtn) {
      syntheticToggleBtn.setAttribute("aria-pressed", String(state.includeSynthetic));
      syntheticToggleBtn.classList.toggle("scope-pill--synthetic", state.includeSynthetic);
    }
    if (syntheticLabelEl) {
      syntheticLabelEl.textContent = state.includeSynthetic
        ? "Kapsam: Gerçek + Test"
        : "Kapsam: Gerçek";
    }
    if (syntheticBannerEl) {
      syntheticBannerEl.hidden = !state.includeSynthetic;
    }
  };

  const setPanelCollapsed = (collapsed) => {
    if (!workspaceEl) return;
    workspaceEl.classList.toggle("is-panel-collapsed", collapsed);
    if (panelToggleBtn) panelToggleBtn.setAttribute("aria-expanded", String(!collapsed));
    if (panelExpandBtn) panelExpandBtn.hidden = !collapsed;
    requestAnimationFrame(() => {
      if (campusMap) campusMap.updateSize();
    });
  };

  if (panelToggleBtn) {
    panelToggleBtn.addEventListener("click", () => setPanelCollapsed(true));
  }
  if (panelExpandBtn) {
    panelExpandBtn.addEventListener("click", () => setPanelCollapsed(false));
  }

  const syncBuildingsReferenceVisibility = () => {
    if (!campusMap) return;
    const hideRef = state.analysis === "buildings";
    const targetVisible = hideRef ? false : state.userBuildingsLayerVisible;
    campusMap.setLayerVisible("buildings", targetVisible);
    if (layerPanelApi) {
      layerPanelApi.syncLayerCheckbox("buildings", targetVisible);
    }
  };

  const clearSelection = () => {
    if (analysisLayers) analysisLayers.setSelectedKey(null);
    if (selectionEl) selectionEl.textContent = "";
    if (selectionSectionEl) selectionSectionEl.hidden = true;
  };

  const openIssueDrawer = (issueId, triggerEl = null) => {
    if (!detailPanel) return;
    if (drawerBackdropEl) drawerBackdropEl.hidden = false;
    detailPanel.open(issueId, { triggerEl });
  };

  const renderDescription = () => {
    if (!descEl) return;
    const meta = ANALYSIS_META[state.analysis] || ANALYSIS_META.heatmap;
    descEl.textContent = "";
    descEl.append(
      el("h3", { className: "analysis-desc-title", text: meta.title }),
      el("p", { className: "analysis-desc-text", text: meta.desc })
    );
  };

  const renderLegend = () => {
    if (!legendEl) return;
    legendEl.textContent = "";

    const title = el("div", { className: "analysis-legend-title" });
    const items = el("div", { className: "analysis-legend-items" });

    if (state.analysis === "heatmap") {
      title.textContent = "Göreli Yoğunluk (Isı Haritası)";
      items.append(
        el("div", { className: "analysis-heat-bar" }, [
          el("span", { text: "Düşük" }),
          el("span", { className: "analysis-heat-gradient", "aria-hidden": "true" }),
          el("span", { text: "Yüksek" }),
        ]),
        el("p", {
          className: "analysis-legend-note",
          text: "Göreli görsel yoğunluk (eşit ağırlıklı); metrekare yoğunluğu değildir.",
        })
      );
    } else if (state.analysis === "grid") {
      title.textContent = "100 m Izgara Yoğunluğu (Aktif Bildirim)";
      [
        { bg: "rgba(185, 28, 28, 0.56)", border: "#7F1D1D", label: "Yüksek (≥ 4)" },
        { bg: "rgba(249, 115, 22, 0.46)", border: "#9A3412", label: "Orta (2–3)" },
        { bg: "rgba(250, 204, 21, 0.42)", border: "#A16207", label: "Düşük (1)" },
        { bg: "rgba(148, 163, 184, 0.32)", border: "#64748B", label: "Yalnız kapalı kayıt" },
        { bg: "rgba(226, 232, 240, 0.25)", border: "#94A3B8", label: "0 kayıt (kampüs içi)" },
      ].forEach((row) => {
        items.appendChild(
          el("span", { className: "analysis-legend-row" }, [
            createLegendSwatch(row),
            el("span", { text: row.label }),
          ])
        );
      });
    } else if (state.analysis === "buildings") {
      title.textContent = "Bina Toplam Bildirim Sayısı";
      [
        { bg: "rgba(220, 38, 38, 0.84)", border: "#7F1D1D", label: "4+ bildirim" },
        { bg: "rgba(251, 146, 60, 0.82)", border: "#9A3412", label: "2–3 bildirim" },
        { bg: "rgba(253, 224, 71, 0.80)", border: "#A16207", label: "1 bildirim" },
        { bg: "rgba(226, 232, 240, 0.70)", border: "#94A3B8", label: "0 bildirim (nötr)" },
      ].forEach((row) => {
        items.appendChild(
          el("span", { className: "analysis-legend-row" }, [
            createLegendSwatch(row),
            el("span", { text: row.label }),
          ])
        );
      });
    } else if (state.analysis === "buffer") {
      title.textContent =
        state.bufferMode === "preset"
          ? "30 m Aktif Sorun Tamponları (EPSG:32636)"
          : `Etkileşimli Tampon (${state.interactiveRadius} m, Tüm Durumlar)`;
      if (state.bufferMode === "preset") {
        [
          { bg: "rgba(96, 165, 250, 0.25)", border: "#2563EB", label: "Kümeli (cluster_size ≥ 2)" },
          { bg: "rgba(96, 165, 250, 0.20)", border: "#2563EB", dashed: true, label: "Tekil (cluster_size = 1)" },
        ].forEach((row) => {
          items.appendChild(
            el("span", { className: "analysis-legend-row" }, [
              createLegendSwatch(row),
              el("span", { text: row.label }),
            ])
          );
        });
      } else {
        [
          { bg: "rgba(96, 165, 250, 0.22)", border: "#2563EB", label: "Metrik tampon poligonu" },
          { bg: "#2563EB", border: "#FFFFFF", circle: true, label: "Seçilen merkez / bildirimler" },
        ].forEach((row) => {
          items.appendChild(
            el("span", { className: "analysis-legend-row" }, [
              createLegendSwatch(row),
              el("span", { text: row.label }),
            ])
          );
        });
      }
    } else if (state.analysis === "clusters") {
      title.textContent = "Benzer Aktif Sorun Çiftleri (≤ 30 m)";
      [
        { bg: "#7C3AED", border: "#7C3AED", label: "Gerçek benzer çift (LineString)" },
        { bg: "#D97706", border: "#D97706", dashed: true, label: "Sentetik içeren çift" },
      ].forEach((row) => {
        items.appendChild(
          el("span", { className: "analysis-legend-row" }, [
            createLegendSwatch(row),
            el("span", { text: row.label }),
          ])
        );
      });
    } else if (state.analysis === "priority") {
      title.textContent = "Bakım Önceliği Sınıfları";
      [
        { bg: "#B91C1C", border: "#FFFFFF", circle: true, label: "Yüksek (≥ 110)" },
        { bg: "#EA580C", border: "#FFFFFF", circle: true, label: "Orta (65 ≤ skor < 110)" },
        { bg: "#0284C7", border: "#FFFFFF", circle: true, label: "Düşük (< 65)" },
      ].forEach((row) => {
        items.appendChild(
          el("span", { className: "analysis-legend-row" }, [
            createLegendSwatch(row),
            el("span", { text: row.label }),
          ])
        );
      });
      items.appendChild(
        el("p", {
          className: "analysis-legend-note",
          text: "Not: Öncelik sınıfı renkleri bildirim durum renklerinden farklıdır.",
        })
      );
    }

    legendEl.append(title, items);
  };

  const renderCategorySelect = (id, value, onChange) => {
    const sel = el("select", { id, className: "form-select" }, [
      el("option", { value: "", text: "Tüm kategoriler" }),
      ...state.categories.map((cat) => {
        const opt = el("option", { value: cat.code, text: cat.name });
        if (cat.code === value) opt.selected = true;
        return opt;
      }),
    ]);
    sel.addEventListener("change", () => onChange(sel.value));
    return sel;
  };

  const renderParams = () => {
    if (!paramsEl) return;
    paramsEl.textContent = "";

    const isInteractive = state.analysis === "buffer" && state.bufferMode === "interactive";
    if (analysisLayers) analysisLayers.setInteractivePickMode(isInteractive);
    if (pickBannerEl) pickBannerEl.hidden = !isInteractive;

    if (state.analysis === "heatmap") {
      const statusSel = el("select", { id: "param-heat-status", className: "form-select" }, [
        { v: "all", t: "Tüm durumlar" },
        { v: "active", t: "Yalnızca aktif (Yeni/İnceleniyor/Planlandı)" },
        { v: "open", t: "Yeni" },
        { v: "in_review", t: "İnceleniyor" },
        { v: "planned", t: "Planlandı" },
        { v: "resolved", t: "Çözüldü" },
        { v: "rejected", t: "Reddedildi" },
      ].map((o) => {
        const opt = el("option", { value: o.v, text: o.t });
        if (o.v === state.heatmapStatus) opt.selected = true;
        return opt;
      }));
      statusSel.addEventListener("change", () => {
        state.heatmapStatus = statusSel.value;
        runActiveAnalysis();
      });

      const catSel = renderCategorySelect("param-heat-category", state.heatmapCategory, (v) => {
        state.heatmapCategory = v;
        runActiveAnalysis();
      });

      paramsEl.append(
        el("div", { className: "form-group" }, [
          el("label", { className: "form-label", for: "param-heat-status", text: "Durum Filtresi" }),
          statusSel,
        ]),
        el("div", { className: "form-group" }, [
          el("label", { className: "form-label", for: "param-heat-category", text: "Kategori Filtresi" }),
          catSel,
        ])
      );
    } else if (state.analysis === "grid") {
      const cb = el("input", { type: "checkbox", id: "param-grid-nonempty" });
      cb.checked = state.gridOnlyNonEmpty;
      cb.addEventListener("change", () => {
        state.gridOnlyNonEmpty = cb.checked;
        runActiveAnalysis();
      });
      paramsEl.append(
        el("label", { className: "analysis-check-row", for: "param-grid-nonempty" }, [
          cb,
          el("span", { text: "Yalnızca dolu hücreleri göster" }),
        ])
      );
    } else if (state.analysis === "buildings") {
      const cb = el("input", { type: "checkbox", id: "param-bldg-issues-only" });
      cb.checked = state.buildingsOnlyWithIssues;
      cb.addEventListener("change", () => {
        state.buildingsOnlyWithIssues = cb.checked;
        runActiveAnalysis();
      });
      paramsEl.append(
        el("label", { className: "analysis-check-row", for: "param-bldg-issues-only" }, [
          cb,
          el("span", { text: "Yalnızca bildirim bulunan binaları göster" }),
        ]),
        el("p", {
          className: "form-help",
          style: "margin: 0;",
          text: "Çift çizimi önlemek için referans bina katmanı bu analizde otomatik gizlenir.",
        })
      );
    } else if (state.analysis === "buffer") {
      const modeSwitch = el("div", { className: "analysis-mode-tabs", role: "tablist" }, [
        el("button", {
          type: "button",
          id: "btn-buffer-mode-preset",
          role: "tab",
          "aria-selected": String(state.bufferMode === "preset"),
          className: state.bufferMode === "preset" ? "btn btn-primary btn-sm" : "btn btn-secondary btn-sm",
          text: "Hazır 30 m",
          onClick: () => {
            if (state.bufferMode === "preset") return;
            state.bufferMode = "preset";
            renderParams();
            renderLegend();
            runActiveAnalysis();
          },
        }),
        el("button", {
          type: "button",
          id: "btn-buffer-mode-interactive",
          role: "tab",
          "aria-selected": String(state.bufferMode === "interactive"),
          className: state.bufferMode === "interactive" ? "btn btn-primary btn-sm" : "btn btn-secondary btn-sm",
          text: "Etkileşimli (5–300 m)",
          onClick: () => {
            if (state.bufferMode === "interactive") return;
            state.bufferMode = "interactive";
            renderParams();
            renderLegend();
            runActiveAnalysis();
          },
        }),
      ]);
      paramsEl.appendChild(modeSwitch);

      if (state.bufferMode === "preset") {
        const catSel = renderCategorySelect("param-buf-category", state.bufferCategory, (v) => {
          state.bufferCategory = v;
          runActiveAnalysis();
        });
        const minInput = el("input", {
          type: "number",
          id: "param-buf-min-cluster",
          className: "form-control",
          min: "1",
          max: "50",
          step: "1",
          value: String(state.bufferMinCluster),
        });
        minInput.addEventListener("change", () => {
          const val = Math.max(1, parseInt(minInput.value, 10) || 1);
          state.bufferMinCluster = val;
          minInput.value = String(val);
          runActiveAnalysis();
        });

        paramsEl.append(
          el("div", { className: "form-group" }, [
            el("label", { className: "form-label", for: "param-buf-category", text: "Kategori" }),
            catSel,
          ]),
          el("div", { className: "form-group" }, [
            el("label", {
              className: "form-label",
              for: "param-buf-min-cluster",
              text: "Minimum cluster_size (merkez dahil)",
            }),
            minInput,
          ])
        );
      } else {
        const coordText = state.interactiveCenter
          ? `${state.interactiveCenter.lat.toFixed(6)}, ${state.interactiveCenter.lon.toFixed(6)}`
          : "Henüz seçilmedi (haritaya tıklayın)";

        const radiusNum = el("input", {
          type: "number",
          id: "param-ibuf-radius",
          className: "form-control",
          min: "5",
          max: "300",
          step: "1",
          value: String(state.interactiveRadius),
        });
        const radiusRange = el("input", {
          type: "range",
          id: "param-ibuf-range",
          className: "analysis-range",
          min: "5",
          max: "300",
          step: "5",
          value: String(state.interactiveRadius),
          "aria-label": "Tampon yarıçapı (metre)",
        });

        radiusRange.addEventListener("input", () => {
          radiusNum.value = radiusRange.value;
          state.interactiveRadius = Number(radiusRange.value);
          renderLegend();
        });
        radiusNum.addEventListener("input", () => {
          const v = Number(radiusNum.value);
          if (Number.isFinite(v) && v >= 5 && v <= 300) {
            radiusRange.value = String(v);
            state.interactiveRadius = v;
            renderLegend();
          }
        });

        const runBtn = el("button", {
          type: "button",
          id: "btn-ibuf-run",
          className: "btn btn-primary btn-sm",
          text: "Analiz Et",
          onClick: () => {
            const rawVal = Number(radiusNum.value);
            if (!Number.isFinite(rawVal) || rawVal < 5 || rawVal > 300) {
              renderAlert(feedbackEl, "danger", "Tampon yarıçapı 5 ile 300 metre arasında olmalıdır.");
              return;
            }
            state.interactiveRadius = rawVal;
            if (!state.interactiveCenter) {
              renderAlert(
                feedbackEl,
                "warning",
                "Lütfen önce haritadan bir merkez noktası seçin."
              );
              return;
            }
            runActiveAnalysis();
          },
        });

        const clearBtn = el("button", {
          type: "button",
          id: "btn-ibuf-clear",
          className: "btn btn-secondary btn-sm",
          text: "Temizle",
          onClick: () => {
            state.interactiveCenter = null;
            if (pickTextEl) {
              pickTextEl.textContent =
                "Etkileşimli tampon merkezi seçmek için haritada bir noktaya tıklayın.";
            }
            clearSelection();
            if (analysisLayers) analysisLayers.clearAll();
            renderAlert(feedbackEl, "info", "");
            renderParams();
            renderInteractiveEmptySummary();
          },
        });

        paramsEl.append(
          el("div", { className: "form-group" }, [
            el("span", { className: "form-label", text: "Seçili Merkez (WGS84)" }),
            el("div", {
              id: "ibuf-coord-chip",
              className: state.interactiveCenter ? "report-coord-chip has-coords" : "report-coord-chip",
              text: coordText,
            }),
          ]),
          el("div", { className: "form-group" }, [
            el("label", { className: "form-label", for: "param-ibuf-radius", text: "Yarıçap (5–300 metre)" }),
            radiusRange,
            radiusNum,
          ]),
          el("div", { className: "analysis-btn-row" }, [runBtn, clearBtn])
        );
      }
    } else if (state.analysis === "clusters") {
      paramsEl.append(
        el("p", {
          className: "form-help",
          style: "margin: 0;",
          text: "Sabit PostGIS kuralı: aynı kampüs, aynı kategori, aktif durumlar, ≤ 30 m (geography). Kapsamı üst çubuktan değiştirebilirsiniz.",
        })
      );
    } else if (state.analysis === "priority") {
      paramsEl.append(
        el("p", {
          className: "form-help",
          style: "margin: 0;",
          text: "Mevcut 4 bileşenli model (Kategori ×15 + Destek ≤20×3 + Yakın Tekrar ≤10×8 + Süre ≤30). Çözülen ve reddedilen kayıtlar hariçtir.",
        })
      );
    }
  };

  const renderInteractiveEmptySummary = () => {
    if (!summaryEl) return;
    summaryEl.textContent = "";
    summaryEl.append(
      el("div", { className: "empty-state", style: "padding: var(--space-3);" }, [
        el("p", { className: "empty-state-title", text: "Merkez noktası bekleniyor" }),
        el("p", {
          className: "text-xs",
          style: "margin: 0;",
          text: "Haritaya tıklayıp bir merkez seçin, 5–300 m yarıçap belirleyin ve Analiz Et düğmesine basın.",
        }),
      ])
    );
  };

  const renderSelectionDetails = (selType, props) => {
    if (!selectionSectionEl || !selectionEl || !props) return;
    selectionSectionEl.hidden = false;
    selectionEl.textContent = "";
    const reduceMotion = Boolean(
      window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches
    );
    requestAnimationFrame(() => {
      if (typeof selectionSectionEl.scrollIntoView === "function") {
        selectionSectionEl.scrollIntoView({
          behavior: reduceMotion ? "auto" : "smooth",
          block: "nearest",
        });
      }
    });

    if (selType === "grid_cell") {
      selectionEl.append(
        createMetricRow("Hücre Kimliği", props.cell_id),
        createMetricRow("Toplam Bildirim", Number(props.total_issue_count) || 0),
        createMetricRow("Aktif Bildirim", Number(props.open_issue_count) || 0),
        createMetricRow("Yoğunluk Sınıfı", DENSITY_LABELS[props.density_level] || props.density_level),
        el("p", {
          className: "form-help",
          style: "margin: 4px 0 0;",
          text: "Kampüs sınırına göre kırpılmış kenar hücreleri 10.000 m²'den küçük olabilir.",
        })
      );
    } else if (selType === "building") {
      const domCode = props.dominant_category_code;
      const domLabel = domCode ? state.categoryNameByCode.get(domCode) || domCode : "Yok";
      selectionEl.append(
        createMetricRow("Bina", formatBuildingLabel(props.building_name, props.building_id)),
        createMetricRow("Toplam Bildirim", Number(props.total_issue_count) || 0),
        createMetricRow("Aktif Bildirim", Number(props.open_issue_count) || 0),
        createMetricRow("Çözülen Bildirim", Number(props.resolved_issue_count) || 0),
        createMetricRow("Toplam Destek", Number(props.total_support_count) || 0),
        createMetricRow("Baskın Kategori", domLabel)
      );
    } else if (selType === "buffer_preset") {
      const inspectBtn = el(
        "button",
        {
          type: "button",
          className: "btn btn-primary btn-sm btn-block",
          style: "margin-top: 8px;",
          onClick: () => openIssueDrawer(props.issue_id, inspectBtn),
        },
        [createIcon("eye", "icon icon-sm"), el("span", { text: "Bildirim Detayını Aç" })]
      );
      const badgeRow = [createStatusBadge(props.status)];
      if (props.is_synthetic) badgeRow.push(el("span", { className: "synthetic-badge", text: "Test Verisi" }));

      selectionEl.append(
        el("div", { className: "badge-row", style: "margin-bottom: 6px;" }, badgeRow),
        el("strong", { className: "text-sm", text: `#${props.issue_id} · ${props.title}` }),
        createMetricRow("Kategori", props.category_name || props.category_code),
        createMetricRow("Yarıçap", `${Number(props.radius_m) || 30} m`),
        createMetricRow("Tampon Alanı", `${Number(props.area_m2 || 0).toFixed(1)} m²`),
        createMetricRow("cluster_size (merkez dahil)", Number(props.cluster_size) || 1),
        inspectBtn
      );
    } else if (selType === "buffer_interactive_issue") {
      const inspectBtn = el(
        "button",
        {
          type: "button",
          className: "btn btn-primary btn-sm btn-block",
          style: "margin-top: 8px;",
          onClick: () => openIssueDrawer(props.issue_id, inspectBtn),
        },
        [createIcon("eye", "icon icon-sm"), el("span", { text: "Bildirim Detayını Aç" })]
      );
      const badgeRow = [createStatusBadge(props.status)];
      if (props.is_synthetic) badgeRow.push(el("span", { className: "synthetic-badge", text: "Test Verisi" }));

      selectionEl.append(
        el("div", { className: "badge-row", style: "margin-bottom: 6px;" }, badgeRow),
        el("strong", { className: "text-sm", text: `#${props.issue_id} · ${props.title}` }),
        createMetricRow("Kategori", props.category_name || props.category_code),
        createMetricRow("Merkeze Uzaklık", `${Number(props.distance_m).toFixed(2)} m`),
        createMetricRow("Bina", formatBuildingLabel(props.building_name, props.building_id)),
        createMetricRow("Tarih", formatDateTr(props.created_at)),
        inspectBtn
      );
    } else if (selType === "cluster_pair") {
      const btn1 = el("button", {
        type: "button",
        className: "btn btn-secondary btn-sm",
        text: `#${props.issue_id_1} Detay`,
        onClick: () => openIssueDrawer(props.issue_id_1, btn1),
      });
      const btn2 = el("button", {
        type: "button",
        className: "btn btn-secondary btn-sm",
        text: `#${props.issue_id_2} Detay`,
        onClick: () => openIssueDrawer(props.issue_id_2, btn2),
      });
      const headBadges = [
        el("span", { className: "analysis-scope-chip", text: `${Number(props.distance_m).toFixed(2)} m` }),
      ];
      if (props.has_synthetic) {
        headBadges.push(el("span", { className: "synthetic-badge", text: "Sentetik İçerir" }));
      }

      selectionEl.append(
        el("div", { className: "badge-row", style: "margin-bottom: 6px;" }, headBadges),
        createMetricRow("Kategori", props.category_name || props.category_code),
        el("div", { className: "analysis-pair-card" }, [
          el("div", { className: "badge-row" }, [
            el("span", { className: "detail-drawer-id", text: `#${props.issue_id_1}` }),
            createStatusBadge(props.status_1),
          ]),
          el("div", { className: "text-xs", text: props.title_1 }),
        ]),
        el("div", { className: "analysis-pair-card" }, [
          el("div", { className: "badge-row" }, [
            el("span", { className: "detail-drawer-id", text: `#${props.issue_id_2}` }),
            createStatusBadge(props.status_2),
          ]),
          el("div", { className: "text-xs", text: props.title_2 }),
        ]),
        el("div", { className: "analysis-btn-row", style: "margin-top: 6px;" }, [btn1, btn2])
      );
    } else if (selType === "priority_item") {
      const sb = props.score_breakdown || {};
      const inspectBtn = el(
        "button",
        {
          type: "button",
          className: "btn btn-primary btn-sm btn-block",
          style: "margin-top: 8px;",
          onClick: () => openIssueDrawer(props.issue_id, inspectBtn),
        },
        [createIcon("eye", "icon icon-sm"), el("span", { text: "Bildirim Detayını Aç" })]
      );
      const badgeRow = [createStatusBadge(props.status)];
      if (props.is_synthetic) badgeRow.push(el("span", { className: "synthetic-badge", text: "Test Verisi" }));

      selectionEl.append(
        el("div", { className: "badge-row", style: "margin-bottom: 6px;" }, badgeRow),
        el("strong", { className: "text-sm", text: `#${props.issue_id} · ${props.title}` }),
        createMetricRow("Toplam Öncelik Skoru", `${Number(props.priority_score).toFixed(2)} (${PRIORITY_LABELS[props.priority_level] || props.priority_level})`),
        createMetricRow("Kategori Skoru", `${Number(sb.category_score || 0).toFixed(2)} (${props.category_name})`),
        createMetricRow("Destek Skoru", `${Number(sb.support_score || 0).toFixed(2)} (${props.support_count} destek)`),
        createMetricRow("Yakın Tekrar Skoru", `${Number(sb.nearby_repeat_score || 0).toFixed(2)} (${props.nearby_open_count} komşu)`),
        createMetricRow("Açık Kalma Süresi", `${Number(sb.age_score || 0).toFixed(2)} (${Number(props.open_days || 0).toFixed(1)} gün)`),
        el("p", {
          className: "form-help",
          style: "margin: 6px 0 0;",
          text: "Akademik karar destek göstergesidir; resmî bakım önceliği veya otomatik iş emri değildir.",
        }),
        inspectBtn
      );
    }
  };

  const renderLoadingState = () => {
    if (dataLoadingEl) dataLoadingEl.hidden = false;
    if (summaryEl) {
      summaryEl.textContent = "";
      summaryEl.appendChild(
        el("div", { className: "list-state-box", role: "status" }, [
          createIcon("refresh-cw", "icon icon-sm"),
          el("span", { text: "Analiz verisi yükleniyor..." }),
        ])
      );
    }
  };

  const renderErrorState = (message) => {
    setExportGeoJson(null);
    if (dataLoadingEl) dataLoadingEl.hidden = true;
    renderAlert(feedbackEl, "danger", message);
    if (summaryEl) {
      summaryEl.textContent = "";
      summaryEl.appendChild(
        el("div", { className: "list-state-box list-state-box--error", role: "alert" }, [
          createIcon("circle-x", "icon icon-sm"),
          el("p", { className: "text-xs", style: "margin: 0;", text: message }),
          el("button", {
            type: "button",
            className: "btn btn-secondary btn-sm",
            text: "Tekrar Dene",
            onClick: () => runActiveAnalysis(),
          }),
        ])
      );
    }
  };

  const runActiveAnalysis = async () => {
    if (!analysisLayers) return;

    if (activeAbort) {
      activeAbort.abort();
    }
    const seq = ++reqSeq;
    const controller = new AbortController();
    activeAbort = controller;

    clearSelection();
    setExportGeoJson(null);
    renderAlert(feedbackEl, "info", "");
    syncBuildingsReferenceVisibility();

    const synthParam = state.includeSynthetic ? "true" : "false";
    const scopeLabel = state.includeSynthetic ? "real_and_synthetic" : "real_only";

    // Etkileşimli tamponda merkez yoksa bekleyen durumu göster
    if (state.analysis === "buffer" && state.bufferMode === "interactive" && !state.interactiveCenter) {
      analysisLayers.clearAll();
      if (dataLoadingEl) dataLoadingEl.hidden = true;
      renderInteractiveEmptySummary();
      return;
    }

    renderLoadingState();

    try {
      if (state.analysis === "heatmap") {
        const q = new URLSearchParams({
          include_synthetic: synthParam,
          status: state.heatmapStatus,
        });
        if (state.heatmapCategory) q.set("category_code", state.heatmapCategory);

        const data = await apiRequest(`/api/admin/analysis/points?${q.toString()}`, {
          signal: controller.signal,
        });
        if (seq !== reqSeq) return;

        analysisLayers.renderHeatmap(data);
        setExportGeoJson(buildExportFeatureCollection("heatmap", data, scopeLabel));
        if (dataLoadingEl) dataLoadingEl.hidden = true;

        if (data.truncated) {
          renderAlert(
            feedbackEl,
            "warning",
            `Uyarı: Toplam ${data.total_count} kayıttan yalnızca ${data.returned_count} kayıt (üst sınır ${data.max_points}) ısı haritasına dahil edildi. Eksiksiz sonuç için kategori veya durum filtresini daraltın.`
          );
        }

        summaryEl.textContent = "";
        if (data.total_count === 0) {
          summaryEl.appendChild(
            el("div", { className: "empty-state", style: "padding: var(--space-3);" }, [
              el("p", { className: "empty-state-title", text: "Bu filtrede bildirim yok" }),
              el("p", {
                className: "text-xs",
                style: "margin: 0;",
                text: "Isı haritası çizilecek nokta bulunamadı.",
              }),
            ])
          );
        } else {
          summaryEl.append(
            createMetricRow("Toplam Eşleşen Kayıt", data.total_count),
            createMetricRow("Haritaya Alınan Nokta", data.returned_count),
            createMetricRow("Kırpılma (5000 sınırı)", data.truncated ? "Evet (filtre daraltın)" : "Hayır"),
            createMetricRow("Veri Kapsamı", state.includeSynthetic ? "Gerçek + Sentetik" : "Yalnızca Gerçek")
          );
        }
      } else if (state.analysis === "grid") {
        const q = new URLSearchParams({
          include_synthetic: synthParam,
          only_non_empty: state.gridOnlyNonEmpty ? "true" : "false",
        });
        const data = await apiRequest(`/api/admin/analysis/density-grid?${q.toString()}`, {
          signal: controller.signal,
        });
        if (seq !== reqSeq) return;

        analysisLayers.renderDensityGrid(data);
        setExportGeoJson(buildExportFeatureCollection("grid", data, scopeLabel));
        if (dataLoadingEl) dataLoadingEl.hidden = true;

        const sum = data.summary || {};
        summaryEl.textContent = "";
        summaryEl.append(
          createMetricRow("Kampüs Hücre Sayısı", sum.total_cells ?? data.total_cells ?? 0),
          createMetricRow("Dolu Hücre", sum.non_empty_cells ?? 0),
          createMetricRow("Aktif Sorunlu Hücre", sum.active_cells ?? 0),
          createMetricRow("Izgaradaki Toplam Bildirim", sum.total_issues_in_grid ?? 0),
          createMetricRow("Izgaradaki Aktif Bildirim", sum.open_issues_in_grid ?? 0),
          createMetricRow("En Yüksek Hücre Aktif", sum.max_open_in_cell ?? 0),
          el("p", {
            className: "form-help",
            style: "margin: 4px 0 0;",
            text: "Ayrıntı görmek için haritada bir hücreye tıklayın.",
          })
        );
      } else if (state.analysis === "buildings") {
        const q = new URLSearchParams({
          include_synthetic: synthParam,
          only_with_issues: state.buildingsOnlyWithIssues ? "true" : "false",
        });
        const data = await apiRequest(`/api/admin/analysis/building-stats?${q.toString()}`, {
          signal: controller.signal,
        });
        if (seq !== reqSeq) return;

        analysisLayers.renderBuildingStats(data);
        setExportGeoJson(buildExportFeatureCollection("buildings", data, scopeLabel));
        if (dataLoadingEl) dataLoadingEl.hidden = true;

        const sum = data.summary || {};
        summaryEl.textContent = "";
        summaryEl.append(
          createMetricRow("Toplam Kampüs Binası", sum.total_buildings ?? 0),
          createMetricRow("Bildirimli Bina", sum.buildings_with_issues ?? 0),
          createMetricRow("Aktif Sorunlu Bina", sum.buildings_with_open_issues ?? 0),
          createMetricRow("Binalarla Eşleşen Toplam", sum.total_issues ?? 0),
          createMetricRow("Binalardaki Aktif", sum.open_issues ?? 0),
          createMetricRow("Binalardaki Destek", sum.total_supports ?? 0),
          el("p", {
            className: "form-help",
            style: "margin: 4px 0 0;",
            text: "Not: Açık alanlardaki bina eşleşmesiz bildirimler bu toplama dahil değildir. İncelemek için bir binaya tıklayın.",
          })
        );
      } else if (state.analysis === "buffer" && state.bufferMode === "preset") {
        const q = new URLSearchParams({
          include_synthetic: synthParam,
          min_cluster_size: String(state.bufferMinCluster),
        });
        if (state.bufferCategory) q.set("category_code", state.bufferCategory);

        const data = await apiRequest(`/api/admin/analysis/buffers?${q.toString()}`, {
          signal: controller.signal,
        });
        if (seq !== reqSeq) return;

        analysisLayers.renderPresetBuffers(data);
        setExportGeoJson(buildExportFeatureCollection("buffer_preset", data, scopeLabel));
        if (dataLoadingEl) dataLoadingEl.hidden = true;

        summaryEl.textContent = "";
        if (data.count === 0) {
          summaryEl.appendChild(
            el("div", { className: "empty-state", style: "padding: var(--space-3);" }, [
              el("p", { className: "empty-state-title", text: "Eşleşen 30 m tampon yok" }),
              el("p", {
                className: "text-xs",
                style: "margin: 0;",
                text: "Filtre kriterlerine uyan aktif bildirim tamponu bulunamadı.",
              }),
            ])
          );
        } else {
          const maxCluster = Math.max(
            ...data.features.map((f) => Number(f.properties && f.properties.cluster_size) || 1)
          );
          const clusteredCnt = data.features.filter(
            (f) => (Number(f.properties && f.properties.cluster_size) || 1) >= 2
          ).length;

          summaryEl.append(
            createMetricRow("Aktif 30 m Tampon Sayısı", data.count),
            createMetricRow("Kümeli Tampon (≥ 2)", clusteredCnt),
            createMetricRow("En Büyük cluster_size", maxCluster),
            el("p", {
              className: "form-help",
              style: "margin: 4px 0 0;",
              text: "cluster_size merkez bildirimi içerir. Örtüşen tampon alanları toplanarak tekil kapsama alanı gibi yorumlanmaz.",
            })
          );
        }
      } else if (state.analysis === "buffer" && state.bufferMode === "interactive") {
        const q = new URLSearchParams({
          lon: String(state.interactiveCenter.lon),
          lat: String(state.interactiveCenter.lat),
          radius_m: String(state.interactiveRadius),
          include_synthetic: synthParam,
        });

        const data = await apiRequest(`/api/admin/buffer-analysis?${q.toString()}`, {
          signal: controller.signal,
        });
        if (seq !== reqSeq) return;

        analysisLayers.renderInteractiveBuffer(data);
        setExportGeoJson(buildExportFeatureCollection("buffer_interactive", data, scopeLabel));
        if (dataLoadingEl) dataLoadingEl.hidden = true;
        if (pickTextEl && state.interactiveCenter) {
          pickTextEl.textContent = `Merkez: ${state.interactiveCenter.lat.toFixed(5)}, ${state.interactiveCenter.lon.toFixed(5)} (${Number(data.radius_m)} m) · Yeni merkez için haritaya tıklayın.`;
        }

        if (!data.in_campus) {
          renderAlert(
            feedbackEl,
            "warning",
            "Seçilen tampon merkezi SAÜ Esentepe Kampüsü sınırı dışındadır (in_campus: false). Sonuçlar kampüs içi kayıtlarla kesişim durumuna göre hesaplanmıştır."
          );
        }

        summaryEl.textContent = "";
        summaryEl.append(
          createMetricRow("Merkez Kampüs İçinde", data.in_campus ? "Evet" : "Hayır (Dışarıda)"),
          createMetricRow("Tampon Yarıçapı", `${Number(data.radius_m)} m`),
          createMetricRow("Tampon Alanı", `${Number(data.area_m2 || 0).toFixed(1)} m²`),
          createMetricRow("Kapsamdaki Bildirim", data.count),
          el("p", {
            className: "form-help",
            style: "margin: 4px 0 0;",
            text: "Etkileşimli tampon tüm durumları (çözülen/reddedilen dahil) kapsar; hazır 30 m tampon ise yalnızca aktif bildirimleri içerir.",
          })
        );

        if (Array.isArray(data.issues) && data.issues.length > 0) {
          const listWrap = el("div", { className: "analysis-mini-list" });
          data.issues.slice(0, 8).forEach((it) => {
            const btn = el(
              "button",
              {
                type: "button",
                className: "analysis-mini-item",
                onClick: () => {
                  analysisLayers.setSelectedKey(`ibuf_issue:${it.issue_id}`);
                  renderSelectionDetails("buffer_interactive_issue", it);
                  if (it.location) analysisLayers.focusLonLat(it.location.lon, it.location.lat);
                },
              },
              [
                el("span", { className: "analysis-mini-title", text: `#${it.issue_id} · ${it.title}` }),
                el("span", { className: "analysis-mini-meta", text: `${Number(it.distance_m).toFixed(1)} m` }),
              ]
            );
            listWrap.appendChild(btn);
          });
          summaryEl.appendChild(listWrap);
        }
      } else if (state.analysis === "clusters") {
        const data = await apiRequest(`/api/admin/clusters?include_synthetic=${synthParam}`, {
          signal: controller.signal,
        });
        if (seq !== reqSeq) return;

        const pairs = Array.isArray(data.pairs) ? data.pairs : [];
        analysisLayers.renderClusters(pairs);
        setExportGeoJson(buildExportFeatureCollection("clusters", pairs, scopeLabel));
        if (dataLoadingEl) dataLoadingEl.hidden = true;

        const uniqueIds = new Set();
        pairs.forEach((p) => {
          uniqueIds.add(p.issue_id_1);
          uniqueIds.add(p.issue_id_2);
        });
        const synthPairs = pairs.filter((p) => p.has_synthetic).length;

        summaryEl.textContent = "";
        if (pairs.length === 0) {
          summaryEl.appendChild(
            el("div", { className: "empty-state", style: "padding: var(--space-3);" }, [
              el("p", { className: "empty-state-title", text: "≤ 30 m benzer aktif çift yok" }),
              el("p", {
                className: "text-xs",
                style: "margin: 0;",
                text: "Bu kapsamda aynı kategoride 30 metre içinde eşleşen aktif bildirim çifti bulunamadı.",
              }),
            ])
          );
        } else {
          summaryEl.append(
            createMetricRow("Benzer Çift Sayısı", pairs.length),
            createMetricRow("Benzersiz Bildirim Sayısı", uniqueIds.size),
            createMetricRow("Sentetik İçeren Çift", synthPairs)
          );

          const listWrap = el("div", { className: "analysis-mini-list" });
          pairs.slice(0, 8).forEach((p) => {
            const btn = el(
              "button",
              {
                type: "button",
                className: "analysis-mini-item",
                onClick: () => {
                  analysisLayers.setSelectedKey(`pair:${p.issue_id_1}_${p.issue_id_2}`);
                  renderSelectionDetails("cluster_pair", p);
                  if (p.location_1) analysisLayers.focusLonLat(p.location_1.lon, p.location_1.lat);
                },
              },
              [
                el("span", {
                  className: "analysis-mini-title",
                  text: `#${p.issue_id_1} ↔ #${p.issue_id_2} (${p.category_name})`,
                }),
                el("span", { className: "analysis-mini-meta", text: `${Number(p.distance_m).toFixed(1)} m` }),
              ]
            );
            listWrap.appendChild(btn);
          });
          summaryEl.appendChild(listWrap);
        }
      } else if (state.analysis === "priority") {
        const data = await apiRequest(`/api/admin/priority?include_synthetic=${synthParam}`, {
          signal: controller.signal,
        });
        if (seq !== reqSeq) return;

        const items = Array.isArray(data.items) ? data.items : [];
        analysisLayers.renderPriority(items);
        setExportGeoJson(buildExportFeatureCollection("priority", items, scopeLabel));
        if (dataLoadingEl) dataLoadingEl.hidden = true;

        const highCnt = items.filter((it) => it.priority_level === "high").length;
        const medCnt = items.filter((it) => it.priority_level === "medium").length;
        const lowCnt = items.filter((it) => it.priority_level === "low").length;

        summaryEl.textContent = "";
        if (items.length === 0) {
          summaryEl.appendChild(
            el("div", { className: "empty-state", style: "padding: var(--space-3);" }, [
              el("p", { className: "empty-state-title", text: "Aktif öncelik kaydı yok" }),
              el("p", {
                className: "text-xs",
                style: "margin: 0;",
                text: "Çözülen ve reddedilen kayıtlar aktif bakım önceliği haritasına dahil edilmez.",
              }),
            ])
          );
        } else {
          summaryEl.append(
            createMetricRow("Aktif Bildirim", items.length),
            createMetricRow("Yüksek (≥ 110)", highCnt),
            createMetricRow("Orta (65 ≤ skor < 110)", medCnt),
            createMetricRow("Düşük (< 65)", lowCnt)
          );

          const listWrap = el("div", { className: "analysis-mini-list" });
          items.slice(0, 6).forEach((it) => {
            const btn = el(
              "button",
              {
                type: "button",
                className: "analysis-mini-item",
                onClick: () => {
                  analysisLayers.setSelectedKey(`priority:${it.issue_id}`);
                  renderSelectionDetails("priority_item", it);
                  if (it.location) analysisLayers.focusLonLat(it.location.lon, it.location.lat);
                },
              },
              [
                el("span", { className: "analysis-mini-title", text: `#${it.issue_id} · ${it.title}` }),
                el("span", { className: "analysis-mini-meta", text: Number(it.priority_score).toFixed(1) }),
              ]
            );
            listWrap.appendChild(btn);
          });
          summaryEl.appendChild(listWrap);
        }

        // URL'den gelen issue_id parametresini bakım önceliği haritasında doğrula ve odakla
        if (state.invalidIssueId) {
          renderAlert(
            feedbackEl,
            "warning",
            "Geçersiz bildirim kimliği (issue_id) parametresi yoksayıldı."
          );
          state.invalidIssueId = false;
        } else if (state.pendingIssueId !== null) {
          const matched = items.find((it) => Number(it.issue_id) === state.pendingIssueId);
          if (matched) {
            analysisLayers.setSelectedKey(`priority:${matched.issue_id}`);
            renderSelectionDetails("priority_item", matched);
            if (matched.location) {
              analysisLayers.focusLonLat(
                Number(matched.location.lon),
                Number(matched.location.lat)
              );
            }
            state.pendingIssueId = null;
          } else {
            renderAlert(
              feedbackEl,
              "warning",
              `#${state.pendingIssueId} numaralı bildirim bu kapsamda aktif bakım önceliği listesinde bulunamadı (çözülmüş, reddedilmiş veya sentetik kapsam dışında olabilir).`
            );
          }
        }
      }
    } catch (err) {
      if (err && err.name === "AbortError") return;
      if (seq !== reqSeq) return;
      analysisLayers.clearAll();
      renderErrorState((err && err.message) || "Mekânsal analiz verisi alınırken bir hata oluştu.");
    }
  };

  // Olay bağlamaları
  radioInputs.forEach((input) => {
    input.checked = input.value === state.analysis;
    input.addEventListener("change", () => {
      if (!input.checked) return;
      state.analysis = input.value;
      if (state.analysis !== "priority") {
        state.pendingIssueId = null;
        state.invalidIssueId = false;
      }
      syncUrl();
      renderDescription();
      renderParams();
      renderLegend();
      runActiveAnalysis();
    });
  });

  if (syntheticToggleBtn) {
    syntheticToggleBtn.addEventListener("click", () => {
      state.includeSynthetic = !state.includeSynthetic;
      syncUrl();
      syncSyntheticUi();
      runActiveAnalysis();
    });
  }

  if (clearSelectionBtn) {
    clearSelectionBtn.addEventListener("click", clearSelection);
  }

  if (exportGeoJsonBtn) {
    exportGeoJsonBtn.addEventListener("click", () => {
      if (!lastExportGeoJson) return;
      const scopeTag = state.includeSynthetic ? "gercek_ve_sentetik" : "yalnizca_gercek";
      const filename = `kampus360_analiz_${state.analysis}_${scopeTag}.geojson`;
      const blob = new Blob([JSON.stringify(lastExportGeoJson, null, 2)], {
        type: "application/geo+json;charset=utf-8",
      });
      const blobUrl = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = blobUrl;
      link.download = filename;
      document.body.appendChild(link);
      link.click();
      link.remove();
      setTimeout(() => URL.revokeObjectURL(blobUrl), 1000);
      showToast("Analiz GeoJSON dosyası indirildi.", "success");
    });
  }

  detailPanel = createIssueDetailPanel({
    drawerEl,
    getSession: getCachedSession,
    mode: "admin",
    onClose: () => {
      if (drawerBackdropEl) drawerBackdropEl.hidden = true;
    },
    onFocusIssue: (issue) => {
      if (analysisLayers && issue && issue.location) {
        analysisLayers.focusLonLat(Number(issue.location.lon), Number(issue.location.lat));
      }
    },
    onStatusUpdated: () => {
      showToast("Bildirim durumu güncellendi.", "success");
      runActiveAnalysis();
    },
  });

  if (drawerBackdropEl) {
    drawerBackdropEl.addEventListener("click", () => detailPanel.close());
  }

  // Harita başlatma
  const setWmsError = (msg) => {
    if (!wmsErrorEl || !wmsErrorTextEl) return;
    if (msg) {
      wmsErrorTextEl.textContent = msg;
      wmsErrorEl.hidden = false;
    } else {
      wmsErrorEl.hidden = true;
    }
  };

  try {
    const config = await fetchCampusConfig();
    state.categories = Array.isArray(config.categories) ? config.categories : [];
    state.categories.forEach((c) => state.categoryNameByCode.set(c.code, c.name));

    campusMap = createCampusMap({
      targetEl: mapEl,
      scaleTargetEl,
      campusConfig: config,
      includeOsm: true,
      fitPadding: [34, 48, 84, 34],
      onStatusChange: (st) => {
        if (mapLoadingEl) mapLoadingEl.hidden = !st.loading;
        if (osmOfflineEl) osmOfflineEl.hidden = !st.osmOffline;
        if (st.wmsError) {
          setWmsError("Yerel GeoServer harita katmanlarına şu anda ulaşılamıyor.");
        } else {
          setWmsError("");
        }
      },
    });

    const namedCount = Array.isArray(config.named_buildings) ? config.named_buildings.length : 0;
    layerPanelApi = mountLayerPanel({
      panelEl: layerPanelEl,
      toggleBtn: layersBtn,
      campusMap,
      namedBuildingCount: namedCount,
      includeIssuesOverlay: false,
      onUserLayerToggle: (layerId, visible) => {
        if (layerId === "buildings") {
          state.userBuildingsLayerVisible = visible;
        }
      },
    });

    analysisLayers = createAnalysisLayerManager({
      campusMap,
      onSelectFeature: (selType, props) => {
        renderSelectionDetails(selType, props);
      },
      onInteractiveMapClick: ({ lon, lat }) => {
        state.interactiveCenter = { lon, lat };
        if (pickTextEl) {
          pickTextEl.textContent = `Merkez seçildi (${lat.toFixed(5)}, ${lon.toFixed(5)}). Analiz çalıştırılıyor...`;
        }
        renderParams();
        runActiveAnalysis();
      },
    });

    if (zoomInBtn) zoomInBtn.addEventListener("click", () => campusMap.zoomIn());
    if (zoomOutBtn) zoomOutBtn.addEventListener("click", () => campusMap.zoomOut());
    if (resetBtn) resetBtn.addEventListener("click", () => campusMap.fitToCampus({ animate: true }));
    if (wmsRetryBtn) wmsRetryBtn.addEventListener("click", () => campusMap.refreshWmsLayers());

    window.__kampus360AnalysisMap = campusMap;
    window.__kampus360AnalysisLayers = analysisLayers;

    syncSyntheticUi();
    setExportGeoJson(null);
    renderDescription();
    renderParams();
    renderLegend();
    await runActiveAnalysis();
  } catch (err) {
    if (mapLoadingEl) mapLoadingEl.hidden = true;
    renderErrorState((err && err.message) || "Mekânsal analiz haritası başlatılamadı.");
  }
}

initAdminAnalysisPage();
