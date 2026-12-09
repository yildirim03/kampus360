/**
 * Kampüs360 — Yönetici Genel Bakış Sayfası (/yonetim)
 * Aşama 6.4: Canlı KPI özetleri, erişilebilir kategori çubuk grafiği, bina özeti,
 * ortak OpenLayers kampüs haritası, R-08 şeffaflığına uygun Son Bildirimler tablosu,
 * sentetik veri kapsam kontrolü ve sağ durum güncelleme çekmecesi.
 */

import { initShell } from "./shell.js";
import { apiRequest } from "../core/api.js";
import { getCachedSession } from "../core/auth.js";
import { ROUTES } from "../core/constants.js";
import {
  createIcon,
  createSkeletonRows,
  createStatusBadge,
  el,
  formatDateTr,
  renderAlert,
  showToast,
} from "../components/ui.js";
import { createIssueDetailPanel } from "../components/issue-detail.js";
import { fetchCampusConfig } from "../map/campus-config.js";
import { createCampusMap } from "../map/campus-map.js";
import { mountLayerPanel, mountMapLegend } from "../map/layer-panel.js";
import { createIssuesLayerController } from "../map/issues-layer.js";

const MAP_ISSUE_LIMIT = 200;
const RECENT_ISSUE_LIMIT = 10;
const TOP_PRIORITY_LIMIT = 5;

const PRIORITY_BADGE_META = Object.freeze({
  high: { label: "Yüksek", range: "skor ≥ 110", className: "priority-badge priority-badge--high" },
  medium: {
    label: "Orta",
    range: "65 ≤ skor < 110",
    className: "priority-badge priority-badge--medium",
  },
  low: { label: "Düşük", range: "skor < 65", className: "priority-badge priority-badge--low" },
});

function createPriorityBadge(level) {
  const meta = PRIORITY_BADGE_META[level] || {
    label: String(level || "Belirsiz"),
    range: "",
    className: "priority-badge priority-badge--low",
  };
  return el("span", {
    className: meta.className,
    title: meta.range ? `${meta.label} (${meta.range})` : meta.label,
    text: meta.label,
  });
}

function readInitialSyntheticFlag() {
  const params = new URLSearchParams(window.location.search);
  const raw = (params.get("include_synthetic") || "").trim().toLowerCase();
  return raw === "1" || raw === "true" || raw === "yes";
}

function normalizeAdminIssueForLayer(item) {
  return {
    id: item.id,
    title: item.title,
    status: item.status,
    is_synthetic: Boolean(item.is_synthetic),
    location: item.location,
    category: {
      code: item.category_code || "",
      name: item.category_name || "",
      color_hex: item.color_hex || "",
    },
  };
}

function formatBuildingName(buildingId, buildingName) {
  if (!buildingId) return "Kampüs açık alanı";
  const name = typeof buildingName === "string" ? buildingName.trim() : "";
  return name || "İsimsiz bina";
}

async function initAdminDashboard() {
  const session = await initShell();
  if (!session || !session.authenticated || !session.user || session.user.role !== "admin") {
    return;
  }

  const syntheticToggleBtn = document.getElementById("admin-synthetic-toggle");
  const syntheticLabelEl = document.getElementById("admin-synthetic-label");
  const syntheticBannerEl = document.getElementById("admin-synthetic-banner");
  const syntheticBannerTextEl = document.getElementById("admin-synthetic-banner-text");
  const alertEl = document.getElementById("admin-dashboard-alert");

  const kpiEls = {
    total: document.getElementById("kpi-total"),
    resolutionRate: document.getElementById("kpi-resolution-rate"),
    open: document.getElementById("kpi-open"),
    inProgress: document.getElementById("kpi-in-progress"),
    in_review: document.getElementById("kpi-in-review"),
    planned: document.getElementById("kpi-planned"),
    resolved: document.getElementById("kpi-resolved"),
    rejected: document.getElementById("kpi-rejected"),
  };
  const kpiLinks = document.querySelectorAll("[data-kpi-status]");
  const manageAllLink = document.getElementById("dash-manage-all-link");
  const priorityAllLink = document.getElementById("dash-priority-all-link");
  const tabPriorityBtn = document.getElementById("dash-tab-priority");
  const tabRecentBtn = document.getElementById("dash-tab-recent");
  const panelPriorityEl = document.getElementById("dash-panel-priority");
  const panelRecentEl = document.getElementById("dash-panel-recent");

  const priorityScopeEl = document.getElementById("dash-priority-scope");
  const priorityTableWrapEl = document.getElementById("dash-priority-table-wrap");
  const priorityTbodyEl = document.getElementById("dash-priority-tbody");
  const priorityCardsEl = document.getElementById("dash-priority-cards");

  const mapEl = document.getElementById("admin-campus-map");
  const mapScopeEl = document.getElementById("dash-map-scope");
  const mapLoadingEl = document.getElementById("admin-map-loading");
  const mapOsmOfflineEl = document.getElementById("admin-map-osm-offline");
  const mapErrorEl = document.getElementById("admin-map-error");
  const mapErrorTextEl = document.getElementById("admin-map-error-text");
  const mapRetryBtn = document.getElementById("admin-map-retry");
  const layersBtn = document.getElementById("admin-btn-layers");
  const zoomInBtn = document.getElementById("admin-btn-zoom-in");
  const zoomOutBtn = document.getElementById("admin-btn-zoom-out");
  const resetBtn = document.getElementById("admin-btn-reset");
  const layerPanelEl = document.getElementById("admin-layer-panel");
  const scaleTargetEl = document.getElementById("admin-map-scale");
  const legendEl = document.getElementById("admin-map-legend");

  const categoryChartEl = document.getElementById("dash-category-chart");
  const categoryTotalEl = document.getElementById("dash-cat-total");
  const buildingSummaryEl = document.getElementById("dash-building-summary");

  const recentScopeEl = document.getElementById("dash-recent-scope");
  const recentTbodyEl = document.getElementById("dash-recent-tbody");
  const recentTableWrapEl = document.getElementById("dash-recent-table-wrap");
  const recentCardsEl = document.getElementById("dash-recent-cards");

  const drawerEl = document.getElementById("admin-detail-drawer");
  const drawerBackdropEl = document.getElementById("admin-drawer-backdrop");

  let includeSynthetic = readInitialSyntheticFlag();
  let campusMap = null;
  let issuesLayer = null;
  let detailPanel = null;
  let loadSeq = 0;
  let loadController = null;

  const setMapError = (msg) => {
    if (!mapErrorEl || !mapErrorTextEl) return;
    if (msg) {
      mapErrorTextEl.textContent = msg;
      mapErrorEl.hidden = false;
    } else {
      mapErrorEl.hidden = true;
    }
  };

  const syncScopeLinks = () => {
    kpiLinks.forEach((link) => {
      const st = link.getAttribute("data-kpi-status") || "";
      const q = new URLSearchParams();
      if (st) q.set("status", st);
      if (includeSynthetic) q.set("include_synthetic", "true");
      const qs = q.toString();
      link.setAttribute("href", qs ? `${ROUTES.adminIssues}?${qs}` : ROUTES.adminIssues);
    });

    if (manageAllLink) {
      manageAllLink.setAttribute(
        "href",
        includeSynthetic ? `${ROUTES.adminIssues}?include_synthetic=true` : ROUTES.adminIssues
      );
    }

    if (priorityAllLink) {
      priorityAllLink.setAttribute(
        "href",
        includeSynthetic ? `${ROUTES.adminPriority}?include_synthetic=true` : ROUTES.adminPriority
      );
    }
  };

  const syncSyntheticUi = (syntheticTotalInDb = null) => {
    if (syntheticToggleBtn) {
      syntheticToggleBtn.setAttribute("aria-pressed", String(includeSynthetic));
      syntheticToggleBtn.classList.toggle("scope-pill--synthetic", includeSynthetic);
    }
    if (syntheticLabelEl) {
      syntheticLabelEl.textContent = includeSynthetic
        ? "Kapsam: Gerçek + Test"
        : "Kapsam: Gerçek";
    }
    if (syntheticBannerEl) {
      syntheticBannerEl.hidden = !includeSynthetic;
    }
    if (syntheticBannerTextEl && includeSynthetic && syntheticTotalInDb !== null) {
      syntheticBannerTextEl.textContent =
        `Sentetik test kayıtları bu ekrana dahil edildi (${syntheticTotalInDb} test kaydı); ` +
        "öğrenci haritası varsayılan olarak yalnızca gerçek kayıtları gösterir.";
    }
    syncScopeLinks();
  };

  const setActiveOpsTab = (tabName) => {
    const showPriority = tabName !== "recent";
    if (tabPriorityBtn) {
      tabPriorityBtn.classList.toggle("is-active", showPriority);
      tabPriorityBtn.setAttribute("aria-selected", String(showPriority));
    }
    if (tabRecentBtn) {
      tabRecentBtn.classList.toggle("is-active", !showPriority);
      tabRecentBtn.setAttribute("aria-selected", String(!showPriority));
    }
    if (panelPriorityEl) panelPriorityEl.hidden = !showPriority;
    if (panelRecentEl) panelRecentEl.hidden = showPriority;
    if (priorityScopeEl) priorityScopeEl.hidden = !showPriority;
    if (recentScopeEl) recentScopeEl.hidden = showPriority;
    if (priorityAllLink) priorityAllLink.hidden = !showPriority;
    if (manageAllLink) manageAllLink.hidden = showPriority;
  };

  if (tabPriorityBtn) {
    tabPriorityBtn.addEventListener("click", () => setActiveOpsTab("priority"));
  }
  if (tabRecentBtn) {
    tabRecentBtn.addEventListener("click", () => setActiveOpsTab("recent"));
  }

  const openDetail = (issueId, { focusMap = false, triggerEl = null } = {}) => {
    const id = Number(issueId);
    if (!Number.isInteger(id) || id <= 0 || !detailPanel) return;
    if (issuesLayer) {
      issuesLayer.setSelectedIssue(id, { focus: focusMap });
    }
    if (drawerBackdropEl) {
      drawerBackdropEl.hidden = false;
    }
    detailPanel.open(id, { triggerEl });
  };

  const renderKpis = (summary) => {
    const safe = summary || {};
    const total = Number(safe.total) || 0;
    const open = Number(safe.open_count) || 0;
    const inReview = Number(safe.in_review_count) || 0;
    const planned = Number(safe.planned_count) || 0;
    const resolved = Number(safe.resolved_count) || 0;
    const rejected = Number(safe.rejected_count) || 0;
    const rate = total > 0 ? `%${Math.round((resolved / total) * 100)}` : "%0";

    if (kpiEls.total) kpiEls.total.textContent = String(total);
    if (kpiEls.resolutionRate) kpiEls.resolutionRate.textContent = rate;
    if (kpiEls.open) kpiEls.open.textContent = String(open);
    if (kpiEls.inProgress) kpiEls.inProgress.textContent = String(inReview + planned);
    if (kpiEls.in_review) kpiEls.in_review.textContent = String(inReview);
    if (kpiEls.planned) kpiEls.planned.textContent = String(planned);
    if (kpiEls.resolved) kpiEls.resolved.textContent = String(resolved);
    if (kpiEls.rejected) kpiEls.rejected.textContent = String(rejected);
  };

  const renderCategoryChart = (byCategory, totalCount) => {
    if (!categoryChartEl) return;
    categoryChartEl.textContent = "";

    const rows = Array.isArray(byCategory) ? byCategory : [];
    const total = Number(totalCount) || 0;
    if (categoryTotalEl) {
      categoryTotalEl.textContent = total > 0 ? `Toplam ${total} kayıt` : "0 kayıt";
    }

    if (total === 0 || rows.length === 0) {
      categoryChartEl.appendChild(
        el("div", { className: "empty-state", style: "padding: var(--space-4);" }, [
          createIcon("chart-column", "icon"),
          el("p", { className: "empty-state-title", text: "Henüz kategori dağılımı verisi yok" }),
          el("p", {
            className: "text-xs",
            style: "margin: 0;",
            text: "Bu kapsamda kayıtlı bildirim olmadığında çubuk grafik çizilmez.",
          }),
        ])
      );
      return;
    }

    const listEl = el("ul", { className: "cat-bar-list", "aria-label": "Kategorilere göre bildirim dağılımı" });
    rows.forEach((cat) => {
      const count = Number(cat.total_count) || 0;
      const pct = total > 0 ? Math.round((count / total) * 1000) / 10 : 0;
      const widthPct = count > 0 ? Math.max(2, Math.min(100, pct)) : 0;
      const color = cat.color_hex || "#2563EB";
      const pctText = `${pct.toFixed(pct % 1 === 0 ? 0 : 1)}%`;

      const rowItem = el("li", { className: "cat-bar-row" }, [
        el("div", { className: "cat-bar-head" }, [
          el("span", { className: "cat-bar-name" }, [
            el("span", {
              className: "detail-category-dot",
              style: `background-color: ${color};`,
              "aria-hidden": "true",
            }),
            el("span", { text: cat.category_name || cat.category_code }),
          ]),
          el("span", { className: "cat-bar-meta", text: `${count} (${pctText})` }),
        ]),
        el(
          "div",
          {
            className: "cat-bar-track",
            role: "progressbar",
            "aria-label": `${cat.category_name || cat.category_code}: ${count} bildirim (${pctText})`,
            "aria-valuenow": String(count),
            "aria-valuemin": "0",
            "aria-valuemax": String(total),
          },
          [
            el("div", {
              className: "cat-bar-fill",
              style: `width: ${widthPct}%; background-color: ${color};`,
            }),
          ]
        ),
      ]);
      listEl.appendChild(rowItem);
    });

    categoryChartEl.appendChild(listEl);
  };

  const renderBuildingSummary = (byBuilding) => {
    if (!buildingSummaryEl) return;
    buildingSummaryEl.textContent = "";

    const rows = Array.isArray(byBuilding) ? byBuilding : [];
    if (rows.length === 0) {
      buildingSummaryEl.appendChild(
        el("div", { className: "empty-state", style: "padding: var(--space-4);" }, [
          createIcon("building", "icon"),
          el("p", { className: "empty-state-title", text: "Bina eşleşmeli bildirim bulunmuyor" }),
          el("p", {
            className: "text-xs",
            style: "margin: 0;",
            text: "Kayıtlı bildirimler bir kampüs binasına eşlendiğinde burada özetlenir.",
          }),
        ])
      );
      return;
    }

    const list = el("ul", { className: "building-summary-list" });
    rows.slice(0, 8).forEach((b) => {
      const name = formatBuildingName(b.building_id, b.building_name);
      const q = new URLSearchParams({ building_id: String(b.building_id) });
      if (includeSynthetic) q.set("include_synthetic", "true");

      list.appendChild(
        el("li", { className: "building-summary-item" }, [
          el("a", { className: "building-summary-link", href: `${ROUTES.adminIssues}?${q.toString()}` }, [
            el("span", { className: "building-summary-name", text: name }),
            el("span", {
              className: "building-summary-counts",
              text: `${Number(b.total_count) || 0} toplam · ${Number(b.active_count) || 0} aktif`,
            }),
          ]),
        ])
      );
    });

    buildingSummaryEl.appendChild(list);
    if (rows.length > 8) {
      buildingSummaryEl.appendChild(
        el("p", {
          className: "text-xs text-muted",
          style: "margin: var(--space-2) 0 0;",
          text: `İlk 8 bina gösteriliyor (API özeti toplam ${rows.length} bina döndürdü).`,
        })
      );
    }
  };

  const buildAnalysisPriorityUrl = (issueId) => {
    const q = new URLSearchParams({
      analysis: "priority",
      issue_id: String(issueId),
    });
    if (includeSynthetic) q.set("include_synthetic", "true");
    return `${ROUTES.adminAnalysis}?${q.toString()}`;
  };

  const renderTopPriority = (items) => {
    if (!priorityTbodyEl || !priorityCardsEl) return;
    priorityTbodyEl.textContent = "";
    priorityCardsEl.textContent = "";

    const all = Array.isArray(items) ? items : [];
    const topItems = all.slice(0, TOP_PRIORITY_LIMIT);

    if (priorityScopeEl) {
      if (all.length === 0) {
        priorityScopeEl.textContent =
          "Bu kapsamda aktif bakım önceliği kaydı bulunmuyor · Akademik karar destek göstergesi; resmî bakım önceliği değildir.";
      } else {
        priorityScopeEl.textContent =
          `Toplam ${all.length} aktif kayıttan en yüksek skorlu ilk ${topItems.length} bildirim · ` +
          "Akademik karar destek göstergesi; resmî bakım önceliği değildir.";
      }
    }

    if (topItems.length === 0) {
      if (priorityTableWrapEl) priorityTableWrapEl.hidden = false;
      priorityCardsEl.hidden = true;
      priorityTbodyEl.appendChild(
        el("tr", {}, [
          el("td", {
            colspan: "7",
            className: "text-muted",
            text: "Bu kapsamda aktif bakım önceliği kaydı bulunmuyor (çözülen ve reddedilen kayıtlar hariçtir).",
          }),
        ])
      );
      return;
    }

    priorityCardsEl.hidden = false;

    topItems.forEach((item, index) => {
      const rank = index + 1;
      const buildingText = formatBuildingName(item.building_id, item.building_name);
      const scoreText = Number(item.priority_score || 0).toFixed(2);
      const mapHref = buildAnalysisPriorityUrl(item.issue_id);

      const titleChildren = [
        el("div", { className: "table-issue-title", text: `#${item.issue_id} · ${item.title}` }),
      ];
      if (item.is_synthetic) {
        titleChildren.push(
          el("span", {
            className: "synthetic-badge",
            text: "Test Verisi",
            style: "margin-top: 4px;",
          })
        );
      }

      const inspectBtn = el(
        "button",
        {
          type: "button",
          className: "btn btn-secondary btn-sm",
          onClick: () => openDetail(item.issue_id, { focusMap: true, triggerEl: inspectBtn }),
        },
        [createIcon("eye", "icon icon-sm"), el("span", { text: "İncele" })]
      );

      const mapLink = el(
        "a",
        {
          className: "btn btn-ghost btn-sm",
          href: mapHref,
          title: "Bakım Önceliği Haritasında göster",
        },
        [createIcon("map-pin", "icon icon-sm"), el("span", { text: "Haritada Göster" })]
      );

      priorityTbodyEl.appendChild(
        el("tr", { "data-issue-id": String(item.issue_id) }, [
          el("td", { className: "priority-rank-cell" }, [
            el("span", { className: "priority-global-rank", text: `#${rank}` }),
          ]),
          el("td", {}, titleChildren),
          el("td", {}, [
            el("span", { className: "detail-category-chip" }, [
              el("span", {
                className: "detail-category-dot",
                style: item.color_hex ? `background-color: ${item.color_hex};` : undefined,
                "aria-hidden": "true",
              }),
              el("span", { text: item.category_name || item.category_code }),
            ]),
          ]),
          el("td", { text: buildingText }),
          el("td", { className: "priority-total-cell" }, [
            el("strong", { className: "priority-total-score", text: scoreText }),
            el("span", { className: "priority-total-max", text: "/ 245" }),
          ]),
          el("td", {}, [createPriorityBadge(item.priority_level)]),
          el("td", {}, [el("div", { className: "table-actions priority-row-actions" }, [inspectBtn, mapLink])]),
        ])
      );

      const mobileInspectBtn = el(
        "button",
        {
          type: "button",
          className: "btn btn-primary btn-sm",
          onClick: () => openDetail(item.issue_id, { focusMap: true, triggerEl: mobileInspectBtn }),
        },
        [createIcon("eye", "icon icon-sm"), el("span", { text: "İncele" })]
      );
      const mobileMapLink = el(
        "a",
        {
          className: "btn btn-secondary btn-sm",
          href: mapHref,
        },
        [createIcon("map-pin", "icon icon-sm"), el("span", { text: "Haritada Göster" })]
      );

      const mobileBadges = [createPriorityBadge(item.priority_level), createStatusBadge(item.status)];
      if (item.is_synthetic) {
        mobileBadges.push(el("span", { className: "synthetic-badge", text: "Test Verisi" }));
      }

      priorityCardsEl.appendChild(
        el("article", { className: "my-issue-mobile-card" }, [
          el("div", { className: "issue-card-top" }, [
            el("span", { className: "detail-drawer-id", text: `Sıra #${rank} · #${item.issue_id}` }),
            el("strong", { className: "priority-total-score", text: `${scoreText} / 245` }),
          ]),
          el("div", { className: "badge-row" }, mobileBadges),
          el("h3", { className: "my-issue-mobile-title", text: item.title }),
          el("div", {
            className: "text-xs text-muted",
            text: `${item.category_name || item.category_code} · ${buildingText}`,
          }),
          el("div", { className: "my-issue-mobile-actions" }, [mobileInspectBtn, mobileMapLink]),
        ])
      );
    });
  };

  const renderRecentIssues = (issues, totalCount) => {
    if (!recentTbodyEl || !recentCardsEl) return;
    recentTbodyEl.textContent = "";
    recentCardsEl.textContent = "";

    const list = Array.isArray(issues) ? issues : [];
    if (recentScopeEl) {
      if (totalCount === 0) {
        recentScopeEl.textContent = "Bu kapsamda henüz kayıtlı bildirim bulunmuyor.";
      } else {
        recentScopeEl.textContent = `Toplam ${totalCount} kayıttan en güncel ${list.length} bildirim gösteriliyor.`;
      }
    }

    if (list.length === 0) {
      if (recentTableWrapEl) recentTableWrapEl.hidden = false;
      recentCardsEl.hidden = true;
      recentTbodyEl.appendChild(
        el("tr", {}, [
          el("td", {
            colspan: "7",
            className: "text-muted",
            text: "Bu kapsamda gösterilecek bildirim bulunmuyor.",
          }),
        ])
      );
      return;
    }

    recentCardsEl.hidden = false;

    list.forEach((issue) => {
      const buildingText = formatBuildingName(issue.building_id, issue.building_name);
      const titleCellChildren = [
        el("div", { className: "table-issue-title", text: `#${issue.id} · ${issue.title}` }),
      ];
      if (issue.is_synthetic) {
        titleCellChildren.push(
          el("span", { className: "synthetic-badge", text: "Test Verisi", style: "margin-top: 4px;" })
        );
      }

      const inspectBtn = el(
        "button",
        {
          type: "button",
          className: "btn btn-secondary btn-sm",
          onClick: () => openDetail(issue.id, { focusMap: true, triggerEl: inspectBtn }),
        },
        [createIcon("eye", "icon icon-sm"), el("span", { text: "İncele" })]
      );

      const tr = el("tr", { "data-issue-id": String(issue.id) }, [
        el("td", {}, titleCellChildren),
        el("td", {}, [
          el("span", { className: "detail-category-chip" }, [
            el("span", {
              className: "detail-category-dot",
              style: issue.color_hex ? `background-color: ${issue.color_hex};` : undefined,
              "aria-hidden": "true",
            }),
            el("span", { text: issue.category_name || issue.category_code }),
          ]),
        ]),
        el("td", { text: buildingText }),
        el("td", {}, [createStatusBadge(issue.status)]),
        el("td", { text: String(Number(issue.support_count) || 0) }),
        el("td", { text: formatDateTr(issue.created_at) }),
        el("td", {}, [inspectBtn]),
      ]);
      recentTbodyEl.appendChild(tr);

      const mobileInspectBtn = el(
        "button",
        {
          type: "button",
          className: "btn btn-primary btn-sm",
          onClick: () => openDetail(issue.id, { focusMap: true, triggerEl: mobileInspectBtn }),
        },
        [createIcon("eye", "icon icon-sm"), el("span", { text: "İncele ve Güncelle" })]
      );

      const cardBadges = [createStatusBadge(issue.status)];
      if (issue.is_synthetic) {
        cardBadges.push(el("span", { className: "synthetic-badge", text: "Test Verisi" }));
      }

      recentCardsEl.appendChild(
        el("article", { className: "my-issue-mobile-card" }, [
          el("div", { className: "issue-card-top" }, [
            el("span", { className: "detail-drawer-id", text: `#${issue.id}` }),
            el("div", { className: "badge-row" }, cardBadges),
          ]),
          el("h3", { className: "my-issue-mobile-title", text: issue.title }),
          el("div", { className: "text-xs text-muted", text: `${issue.category_name || issue.category_code} · ${buildingText}` }),
          el("div", {
            className: "text-xs text-muted",
            text: `${formatDateTr(issue.created_at)} · ${Number(issue.support_count) || 0} destek`,
          }),
          el("div", { className: "my-issue-mobile-actions" }, [mobileInspectBtn]),
        ])
      );
    });
  };

  const loadDashboardData = async () => {
    if (loadController) {
      loadController.abort();
    }
    const seq = ++loadSeq;
    const controller = new AbortController();
    loadController = controller;

    renderAlert(alertEl, "info", "");
    syncSyntheticUi();
    if (priorityTbodyEl) {
      priorityTbodyEl.textContent = "";
      priorityTbodyEl.append(...createSkeletonRows(4, 7));
    }
    if (recentTbodyEl) {
      recentTbodyEl.textContent = "";
      recentTbodyEl.append(...createSkeletonRows(4, 7));
    }

    const synthParam = includeSynthetic ? "true" : "false";
    try {
      const [statsData, issuesData, priorityData] = await Promise.all([
        apiRequest(`/api/admin/stats?include_synthetic=${synthParam}`, { signal: controller.signal }),
        apiRequest(
          `/api/admin/issues?sort=newest&limit=${MAP_ISSUE_LIMIT}&offset=0&include_synthetic=${synthParam}`,
          { signal: controller.signal }
        ),
        apiRequest(`/api/admin/priority?include_synthetic=${synthParam}`, {
          signal: controller.signal,
        }),
      ]);
      if (seq !== loadSeq) return;

      const summary = (statsData && statsData.summary) || {};
      const syntheticTotalInDb = Number(statsData && statsData.synthetic_total_in_db) || 0;
      syncSyntheticUi(syntheticTotalInDb);

      renderKpis(summary);
      renderCategoryChart(statsData && statsData.by_category, summary.total);
      renderBuildingSummary(statsData && statsData.by_building);

      const loadedIssues = Array.isArray(issuesData && issuesData.issues) ? issuesData.issues : [];
      const totalIssues =
        issuesData && Number.isFinite(Number(issuesData.total_count))
          ? Number(issuesData.total_count)
          : loadedIssues.length;

      if (issuesLayer) {
        issuesLayer.setIssues(loadedIssues.map(normalizeAdminIssueForLayer));
      }
      if (mapScopeEl) {
        const scopeLabel = includeSynthetic ? "Gerçek + sentetik kapsam" : "Yalnızca gerçek kayıtlar";
        if (totalIssues === 0) {
          mapScopeEl.textContent = `${scopeLabel} · Haritada kayıtlı bildirim yok.`;
        } else if (loadedIssues.length < totalIssues) {
          mapScopeEl.textContent = `${scopeLabel} · Toplam ${totalIssues} kayıttan en güncel ${loadedIssues.length} işaretçi haritada gösteriliyor.`;
        } else {
          mapScopeEl.textContent = `${scopeLabel} · ${totalIssues} bildirim haritada gösteriliyor.`;
        }
      }

      renderTopPriority(priorityData && priorityData.items);
      renderRecentIssues(loadedIssues.slice(0, RECENT_ISSUE_LIMIT), totalIssues);
    } catch (err) {
      if (err && err.name === "AbortError") return;
      if (seq !== loadSeq) return;
      renderAlert(
        alertEl,
        "danger",
        (err && err.message) || "Yönetici genel bakış verileri yüklenirken bir hata oluştu."
      );
    }
  };

  if (syntheticToggleBtn) {
    syntheticToggleBtn.addEventListener("click", () => {
      includeSynthetic = !includeSynthetic;
      const url = new URL(window.location.href);
      if (includeSynthetic) {
        url.searchParams.set("include_synthetic", "true");
      } else {
        url.searchParams.delete("include_synthetic");
      }
      window.history.replaceState({}, "", url.pathname + url.search);
      loadDashboardData();
    });
  }

  detailPanel = createIssueDetailPanel({
    drawerEl,
    getSession: getCachedSession,
    mode: "admin",
    onClose: () => {
      if (drawerBackdropEl) drawerBackdropEl.hidden = true;
      if (issuesLayer) issuesLayer.setSelectedIssue(null);
    },
    onFocusIssue: (issue) => {
      if (issuesLayer && issue && issue.location) {
        issuesLayer.focusLonLat(Number(issue.location.lon), Number(issue.location.lat));
      }
    },
    onStatusUpdated: () => {
      showToast("Bildirim durumu güncellendi.", "success");
      loadDashboardData();
    },
  });

  if (drawerBackdropEl) {
    drawerBackdropEl.addEventListener("click", () => detailPanel.close());
  }

  mountMapLegend(legendEl);

  const bootAdminMap = async () => {
    if (!mapEl) return;
    setMapError("");
    if (mapLoadingEl) mapLoadingEl.hidden = false;

    try {
      const config = await fetchCampusConfig();
      campusMap = createCampusMap({
        targetEl: mapEl,
        scaleTargetEl,
        campusConfig: config,
        includeOsm: true,
        fitPadding: [30, 44, 48, 30],
        onStatusChange: (st) => {
          if (mapLoadingEl) mapLoadingEl.hidden = !st.loading;
          if (mapOsmOfflineEl) mapOsmOfflineEl.hidden = !st.osmOffline;
          if (st.wmsError) {
            setMapError("Yerel GeoServer harita katmanlarına şu anda ulaşılamıyor.");
          } else {
            setMapError("");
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

      issuesLayer = createIssuesLayerController({
        campusMap,
        isPickingActive: () => false,
        onSelectIssue: (issueId) => {
          openDetail(issueId, { focusMap: false });
        },
      });

      if (zoomInBtn) zoomInBtn.addEventListener("click", () => campusMap.zoomIn());
      if (zoomOutBtn) zoomOutBtn.addEventListener("click", () => campusMap.zoomOut());
      if (resetBtn) resetBtn.addEventListener("click", () => campusMap.fitToCampus({ animate: true }));

      window.__kampus360AdminMap = campusMap;
      window.__kampus360AdminIssuesLayer = issuesLayer;
    } catch (err) {
      if (mapLoadingEl) mapLoadingEl.hidden = true;
      setMapError((err && err.message) || "Kampüs harita yapılandırması yüklenemedi.");
    }
  };

  if (mapRetryBtn) {
    mapRetryBtn.addEventListener("click", () => {
      if (campusMap) {
        campusMap.refreshWmsLayers();
      } else {
        bootAdminMap().then(() => loadDashboardData());
      }
    });
  }

  syncSyntheticUi();
  await bootAdminMap();
  await loadDashboardData();
}

initAdminDashboard();
