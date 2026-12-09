/**
 * Kampüs360 — Bakım Öncelikleri ve Karar Destek Sistemi (/yonetim/oncelikler)
 * Aşama 6.5.3: GET /api/admin/priority verisiyle açıklanabilir 4 bileşenli skor görselleştirmesi,
 * öncelik özet kartları, çoklu filtreleme/arama/sıralama/sayfalama, sentetik kapsam senkronizasyonu,
 * ortak yönetici detay çekmecesi ve Bakım Önceliği Haritasına doğrudan bağlantı.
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
  renderAlert,
  showToast,
} from "../components/ui.js";
import { createIssueDetailPanel } from "../components/issue-detail.js";
import { fetchCampusConfig } from "../map/campus-config.js";

const PAGE_SIZE = 15;
const THEORETICAL_MAX_SCORE = 245;

const PRIORITY_LEVEL_META = Object.freeze({
  high: {
    label: "Yüksek",
    rangeText: "skor ≥ 110",
    badgeClass: "priority-badge priority-badge--high",
  },
  medium: {
    label: "Orta",
    rangeText: "65 ≤ skor < 110",
    badgeClass: "priority-badge priority-badge--medium",
  },
  low: {
    label: "Düşük",
    rangeText: "skor < 65",
    badgeClass: "priority-badge priority-badge--low",
  },
});

const SCORE_COMPONENTS = Object.freeze([
  { key: "category_score", shortLabel: "Kat", fullLabel: "Kategori", color: "#2563EB" },
  { key: "support_score", shortLabel: "Des", fullLabel: "Destek", color: "#0D9488" },
  { key: "nearby_repeat_score", shortLabel: "Tek", fullLabel: "Yakın tekrar", color: "#8B5CF6" },
  { key: "age_score", shortLabel: "Sür", fullLabel: "Açık kalma süresi", color: "#D97706" },
]);

function readInitialUrlState() {
  const params = new URLSearchParams(window.location.search);
  const rawSynth = (params.get("include_synthetic") || "").trim().toLowerCase();
  const rawLevel = (params.get("priority_level") || "").trim().toLowerCase();
  const rawStatus = (params.get("status") || "").trim().toLowerCase();
  const rawSort = (params.get("sort") || "").trim().toLowerCase();
  return {
    includeSynthetic: rawSynth === "1" || rawSynth === "true" || rawSynth === "yes",
    priorityLevel: PRIORITY_LEVEL_META[rawLevel] ? rawLevel : "",
    categoryCode: (params.get("category_code") || "").trim(),
    status: ["open", "in_review", "planned"].includes(rawStatus) ? rawStatus : "",
    buildingId: (params.get("building_id") || "").trim(),
    search: (params.get("search") || "").trim(),
    sort: rawSort === "score_asc" ? "score_asc" : "score_desc",
  };
}

function formatScoreValue(val) {
  const num = Number(val);
  if (!Number.isFinite(num)) return "0.00";
  return num.toFixed(2);
}

function formatCompactScore(val) {
  const num = Number(val);
  if (!Number.isFinite(num)) return "0";
  if (Math.abs(num - Math.round(num)) < 0.005) {
    return String(Math.round(num));
  }
  return num.toFixed(1);
}

function formatBuildingLabel(buildingId, buildingName) {
  if (!buildingId) return "Kampüs açık alanı";
  const trimmed = typeof buildingName === "string" ? buildingName.trim() : "";
  return trimmed || `İsimsiz OSM binası (#${buildingId})`;
}

function createPriorityBadge(level) {
  const meta = PRIORITY_LEVEL_META[level] || {
    label: String(level || "Belirsiz"),
    rangeText: "",
    badgeClass: "priority-badge priority-badge--low",
  };
  return el("span", {
    className: meta.badgeClass,
    title: meta.rangeText ? `${meta.label} (${meta.rangeText})` : meta.label,
    text: meta.label,
  });
}

function createScoreBreakdownCell(item) {
  const sb = item.score_breakdown || {};
  const totalScore = Number(item.priority_score) || 0;
  const barScale = Math.max(totalScore, THEORETICAL_MAX_SCORE);

  const values = SCORE_COMPONENTS.map((comp) => ({
    ...comp,
    value: Number(sb[comp.key]) || 0,
  }));

  const ariaSummary =
    `Toplam ${formatScoreValue(totalScore)} / ${THEORETICAL_MAX_SCORE}. ` +
    values.map((c) => `${c.fullLabel}: ${formatScoreValue(c.value)}`).join(", ");

  const segments = values
    .filter((c) => c.value > 0)
    .map((c) => {
      const pct = Math.max(1.5, (c.value / barScale) * 100);
      return el("span", {
        className: "score-bar-segment",
        style: `width: ${pct.toFixed(2)}%; background-color: ${c.color};`,
        title: `${c.fullLabel}: ${formatScoreValue(c.value)}`,
      });
    });

  const barEl = el(
    "div",
    {
      className: "score-bar-track",
      role: "img",
      "aria-label": ariaSummary,
    },
    segments
  );

  const detailMeta = {
    category_score: `${item.category_name || item.category_code}`,
    support_score: `${Number(item.support_count) || 0} destek`,
    nearby_repeat_score: `${Number(item.nearby_open_count) || 0} yakın aktif`,
    age_score: `${Number(item.open_days || 0).toFixed(1)} gün`,
  };

  const partsRow = el(
    "div",
    { className: "score-parts-list" },
    values.map((c) =>
      el(
        "span",
        {
          className: "score-part-item",
          title: `${c.fullLabel}: ${formatScoreValue(c.value)} (${detailMeta[c.key]})`,
        },
        [
          el("span", {
            className: "score-legend-dot",
            style: `background-color: ${c.color};`,
            "aria-hidden": "true",
          }),
          el("span", {
            className: "score-part-label",
            text: `${c.shortLabel}:`,
          }),
          el("strong", {
            className: "score-part-val",
            text: formatCompactScore(c.value),
          }),
        ]
      )
    )
  );

  return el("div", { className: "score-breakdown-box" }, [barEl, partsRow]);
}

async function initAdminPriorityPage() {
  const session = await initShell();
  if (!session || !session.authenticated || !session.user || session.user.role !== "admin") {
    return;
  }

  const syntheticToggleBtn = document.getElementById("admin-synthetic-toggle");
  const syntheticLabelEl = document.getElementById("admin-synthetic-label");
  const syntheticBannerEl = document.getElementById("admin-synthetic-banner");

  const kpiCards = document.querySelectorAll("[data-priority-card]");
  const kpiTotalEl = document.getElementById("prio-kpi-total");
  const kpiHighEl = document.getElementById("prio-kpi-high");
  const kpiMediumEl = document.getElementById("prio-kpi-medium");
  const kpiLowEl = document.getElementById("prio-kpi-low");

  const filterForm = document.getElementById("priority-filters");
  const filterToggleBtn = document.getElementById("prio-filter-toggle-btn");
  const filterCountBadge = document.getElementById("prio-filter-count");
  const catSel = document.getElementById("prio-f-category");
  const statusSel = document.getElementById("prio-f-status");
  const buildingSel = document.getElementById("prio-f-building");
  const searchInput = document.getElementById("prio-f-search");
  const sortSel = document.getElementById("prio-f-sort");
  const resetBtn = document.getElementById("prio-f-reset");

  const alertEl = document.getElementById("priority-alert");
  const scopeInfoEl = document.getElementById("priority-scope-info");
  const paginationEl = document.getElementById("priority-pagination");
  const prevBtn = document.getElementById("prio-prev-btn");
  const nextBtn = document.getElementById("prio-next-btn");
  const pageLabelEl = document.getElementById("prio-page-label");

  const stateBoxEl = document.getElementById("priority-state");
  const tableWrapEl = document.getElementById("priority-table-wrap");
  const tbodyEl = document.getElementById("priority-tbody");
  const cardsEl = document.getElementById("priority-cards");

  const drawerEl = document.getElementById("priority-detail-drawer");
  const drawerBackdropEl = document.getElementById("priority-drawer-backdrop");

  const initial = readInitialUrlState();
  const state = {
    includeSynthetic: initial.includeSynthetic,
    priorityLevel: initial.priorityLevel,
    categoryCode: initial.categoryCode,
    status: initial.status,
    buildingId: initial.buildingId,
    search: initial.search,
    sort: initial.sort,
    page: 1,
    allItems: [],
    selectedIssueId: null,
    configCategories: [],
    configBuildings: [],
  };

  let detailPanel = null;
  let loadSeq = 0;
  let loadController = null;

  const buildAnalysisPriorityUrl = (issueId) => {
    const q = new URLSearchParams({
      analysis: "priority",
      issue_id: String(issueId),
    });
    if (state.includeSynthetic) {
      q.set("include_synthetic", "true");
    }
    return `${ROUTES.adminAnalysis}?${q.toString()}`;
  };

  const syncUrl = () => {
    const q = new URLSearchParams();
    if (state.includeSynthetic) q.set("include_synthetic", "true");
    if (state.priorityLevel) q.set("priority_level", state.priorityLevel);
    if (state.categoryCode) q.set("category_code", state.categoryCode);
    if (state.status) q.set("status", state.status);
    if (state.buildingId) q.set("building_id", state.buildingId);
    if (state.search) q.set("search", state.search);
    if (state.sort !== "score_desc") q.set("sort", state.sort);
    const qs = q.toString();
    window.history.replaceState(
      {},
      "",
      qs ? `${window.location.pathname}?${qs}` : window.location.pathname
    );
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

  const syncFilterControls = () => {
    if (catSel) catSel.value = state.categoryCode;
    if (statusSel) statusSel.value = state.status;
    if (buildingSel) buildingSel.value = state.buildingId;
    if (searchInput && searchInput.value !== state.search) {
      searchInput.value = state.search;
    }
    if (sortSel) sortSel.value = state.sort;
    if (filterCountBadge) {
      const adv = [state.categoryCode, state.status, state.buildingId].filter(Boolean).length;
      filterCountBadge.textContent = String(adv);
      filterCountBadge.hidden = adv === 0;
    }

    kpiCards.forEach((btn) => {
      const cardLevel = btn.getAttribute("data-priority-card") || "";
      const active = cardLevel === state.priorityLevel;
      btn.classList.toggle("is-active", active);
      btn.setAttribute("aria-pressed", String(active));
    });
  };

  const populateFilterOptions = () => {
    if (catSel) {
      const catMap = new Map();
      state.configCategories.forEach((c) => {
        catMap.set(c.code, c.name);
      });
      state.allItems.forEach((it) => {
        if (it.category_code && !catMap.has(it.category_code)) {
          catMap.set(it.category_code, it.category_name || it.category_code);
        }
      });

      const current = state.categoryCode;
      catSel.textContent = "";
      catSel.appendChild(el("option", { value: "", text: "Tüm kategoriler" }));
      Array.from(catMap.entries())
        .sort((a, b) => a[1].localeCompare(b[1], "tr"))
        .forEach(([code, name]) => {
          const opt = el("option", { value: code, text: name });
          if (code === current) opt.selected = true;
          catSel.appendChild(opt);
        });
    }

    if (buildingSel) {
      const bMap = new Map();
      state.configBuildings.forEach((b) => {
        if (b && b.id) {
          bMap.set(String(b.id), formatBuildingLabel(b.id, b.name));
        }
      });
      state.allItems.forEach((it) => {
        if (it.building_id) {
          const idStr = String(it.building_id);
          if (!bMap.has(idStr)) {
            bMap.set(idStr, formatBuildingLabel(it.building_id, it.building_name));
          }
        }
      });

      const current = state.buildingId;
      buildingSel.textContent = "";
      buildingSel.append(
        el("option", { value: "", text: "Tüm binalar ve açık alanlar" }),
        el("option", { value: "__open_area__", text: "Kampüs açık alanı (bina dışı)" })
      );
      Array.from(bMap.entries())
        .sort((a, b) => a[1].localeCompare(b[1], "tr"))
        .forEach(([idStr, name]) => {
          const opt = el("option", { value: idStr, text: name });
          if (idStr === current) opt.selected = true;
          buildingSel.appendChild(opt);
        });
      if (current === "__open_area__") {
        buildingSel.value = "__open_area__";
      }
    }
  };

  const renderKpis = () => {
    const total = state.allItems.length;
    let high = 0;
    let medium = 0;
    let low = 0;
    state.allItems.forEach((it) => {
      if (it.priority_level === "high") high += 1;
      else if (it.priority_level === "medium") medium += 1;
      else if (it.priority_level === "low") low += 1;
    });

    if (kpiTotalEl) kpiTotalEl.textContent = String(total);
    if (kpiHighEl) kpiHighEl.textContent = String(high);
    if (kpiMediumEl) kpiMediumEl.textContent = String(medium);
    if (kpiLowEl) kpiLowEl.textContent = String(low);
  };

  const hasActiveFilters = () =>
    Boolean(
      state.priorityLevel ||
        state.categoryCode ||
        state.status ||
        state.buildingId ||
        state.search
    );

  const getFilteredAndSortedItems = () => {
    const searchLower = state.search.trim().toLocaleLowerCase("tr");
    const numericSearch = searchLower.replace(/^#/, "");

    const filtered = state.allItems.filter((it) => {
      if (state.priorityLevel && it.priority_level !== state.priorityLevel) {
        return false;
      }
      if (state.categoryCode && it.category_code !== state.categoryCode) {
        return false;
      }
      if (state.status && it.status !== state.status) {
        return false;
      }
      if (state.buildingId === "__open_area__") {
        if (it.building_id !== null && it.building_id !== undefined) return false;
      } else if (state.buildingId) {
        if (String(it.building_id || "") !== state.buildingId) return false;
      }
      if (searchLower) {
        const titleHit = (it.title || "").toLocaleLowerCase("tr").includes(searchLower);
        const idHit =
          numericSearch.length > 0 && String(it.issue_id).includes(numericSearch);
        if (!titleHit && !idHit) return false;
      }
      return true;
    });

    // API deterministik azalan sırada döner; artan seçilirse deterministik sıra korunarak ters çevrilir
    if (state.sort === "score_asc") {
      return [...filtered].reverse();
    }
    return filtered;
  };

  const highlightSelectedRows = () => {
    if (tbodyEl) {
      tbodyEl.querySelectorAll("tr[data-issue-id]").forEach((tr) => {
        const isSel =
          state.selectedIssueId !== null &&
          Number(tr.getAttribute("data-issue-id")) === state.selectedIssueId;
        tr.classList.toggle("is-selected-row", isSel);
      });
    }
    if (cardsEl) {
      cardsEl.querySelectorAll("article[data-issue-id]").forEach((card) => {
        const isSel =
          state.selectedIssueId !== null &&
          Number(card.getAttribute("data-issue-id")) === state.selectedIssueId;
        card.classList.toggle("is-selected", isSel);
      });
    }
  };

  const openDetail = (issueId, triggerEl = null) => {
    const id = Number(issueId);
    if (!Number.isInteger(id) || id <= 0 || !detailPanel) return;
    state.selectedIssueId = id;
    highlightSelectedRows();
    if (drawerBackdropEl) drawerBackdropEl.hidden = false;
    detailPanel.open(id, { triggerEl });
  };

  const showLoadingState = () => {
    if (cardsEl) cardsEl.hidden = true;
    if (paginationEl) paginationEl.hidden = true;
    if (stateBoxEl) stateBoxEl.hidden = true;
    if (tableWrapEl && tbodyEl) {
      tableWrapEl.hidden = false;
      tbodyEl.textContent = "";
      tbodyEl.append(...createSkeletonRows(5, 7));
    }
  };

  const showErrorState = (message) => {
    if (tableWrapEl) tableWrapEl.hidden = true;
    if (cardsEl) cardsEl.hidden = true;
    if (paginationEl) paginationEl.hidden = true;
    renderAlert(alertEl, "danger", message);
    if (scopeInfoEl) {
      scopeInfoEl.textContent = "Veriler alınamadı.";
    }
    if (stateBoxEl) {
      stateBoxEl.hidden = false;
      stateBoxEl.className = "list-state-box list-state-box--error";
      stateBoxEl.textContent = "";
      stateBoxEl.append(
        createIcon("circle-x", "icon icon-sm"),
        el("p", { style: "margin: 0;", text: message }),
        el("button", {
          type: "button",
          id: "prio-retry-btn",
          className: "btn btn-secondary btn-sm",
          text: "Tekrar Dene",
          onClick: () => loadPriorityData(),
        })
      );
    }
  };

  const renderList = () => {
    syncFilterControls();
    syncUrl();

    const totalScopeCount = state.allItems.length;
    const filteredItems = getFilteredAndSortedItems();
    const filteredCount = filteredItems.length;
    const isFilteredOrReversed = hasActiveFilters() || state.sort !== "score_desc";

    const totalPages = Math.max(1, Math.ceil(filteredCount / PAGE_SIZE));
    if (state.page > totalPages) state.page = totalPages;
    if (state.page < 1) state.page = 1;

    const startIdx = (state.page - 1) * PAGE_SIZE;
    const pageItems = filteredItems.slice(startIdx, startIdx + PAGE_SIZE);
    const scopeLabel = state.includeSynthetic ? "Gerçek + Test kapsamı" : "Yalnızca gerçek kapsam";

    if (scopeInfoEl) {
      if (totalScopeCount === 0) {
        scopeInfoEl.textContent = `${scopeLabel} · Aktif bakım önceliği kaydı bulunmuyor.`;
      } else if (filteredCount === 0) {
        scopeInfoEl.textContent = `${scopeLabel} · Toplam ${totalScopeCount} aktif kayıttan filtrelerle eşleşen kayıt yok.`;
      } else {
        const rangeStart = startIdx + 1;
        const rangeEnd = startIdx + pageItems.length;
        if (hasActiveFilters()) {
          scopeInfoEl.textContent = `${scopeLabel} · Filtrelenen ${filteredCount} / ${totalScopeCount} aktif kayıttan ${rangeStart}–${rangeEnd} arası gösteriliyor.`;
        } else {
          scopeInfoEl.textContent = `${scopeLabel} · Toplam ${totalScopeCount} aktif kayıttan ${rangeStart}–${rangeEnd} arası gösteriliyor.`;
        }
      }
    }

    if (paginationEl) {
      const showPag = filteredCount > PAGE_SIZE;
      paginationEl.hidden = !showPag;
      if (pageLabelEl) {
        pageLabelEl.textContent = `Sayfa ${state.page} / ${totalPages}`;
      }
      if (prevBtn) prevBtn.disabled = state.page <= 1;
      if (nextBtn) nextBtn.disabled = state.page >= totalPages;
    }

    if (tbodyEl) tbodyEl.textContent = "";
    if (cardsEl) cardsEl.textContent = "";

    if (filteredCount === 0) {
      if (tableWrapEl) tableWrapEl.hidden = true;
      if (cardsEl) cardsEl.hidden = true;
      if (stateBoxEl) {
        stateBoxEl.hidden = false;
        stateBoxEl.className = "list-state-box";
        stateBoxEl.textContent = "";
        if (totalScopeCount === 0) {
          stateBoxEl.append(
            createIcon("chart-column", "icon"),
            el("p", {
              className: "empty-state-title",
              style: "margin: 0;",
              text: "Bu kapsamda aktif bakım önceliği kaydı yok",
            }),
            el("p", {
              className: "text-xs text-muted",
              style: "margin: 0;",
              text: "Çözülen ve reddedilen kayıtlar aktif bakım önceliği listesine dahil edilmez.",
            })
          );
        } else {
          stateBoxEl.append(
            createIcon("funnel", "icon"),
            el("p", {
              className: "empty-state-title",
              style: "margin: 0;",
              text: "Bu filtrelere uygun aktif bildirim bulunamadı",
            }),
            el("button", {
              type: "button",
              className: "btn btn-secondary btn-sm",
              text: "Filtreleri Temizle",
              onClick: () => resetFilters(),
            })
          );
        }
      }
      return;
    }

    if (stateBoxEl) stateBoxEl.hidden = true;
    if (tableWrapEl) tableWrapEl.hidden = false;
    if (cardsEl) cardsEl.hidden = false;

    pageItems.forEach((item, idxOnPage) => {
      const filteredRank = startIdx + idxOnPage + 1;
      const buildingText = formatBuildingLabel(item.building_id, item.building_name);
      const mapHref = buildAnalysisPriorityUrl(item.issue_id);

      // Genel sıra her zaman korunur; filtre/ters sıralama varsa filtrelenmiş sıra ayrıca gösterilir
      const rankChildren = [
        el("span", {
          className: "priority-global-rank",
          text: isFilteredOrReversed ? `Genel #${item.globalRank}` : `#${item.globalRank}`,
        }),
      ];
      if (isFilteredOrReversed) {
        rankChildren.push(
          el("span", {
            className: "priority-filtered-rank",
            text: `Liste ${filteredRank}.`,
          })
        );
      }

      const titleChildren = [
        el("div", { className: "table-issue-title", text: item.title }),
        el("div", { className: "priority-title-sub" }, [
          el("span", { className: "detail-drawer-id", text: `#${item.issue_id}` }),
          ...(item.is_synthetic
            ? [el("span", { className: "synthetic-badge", text: "Test Verisi" })]
            : []),
        ]),
      ];

      const inspectBtn = el(
        "button",
        {
          type: "button",
          className: "btn btn-secondary btn-sm",
          onClick: () => openDetail(item.issue_id, inspectBtn),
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

      const scoreSummaryCell = el("div", { className: "priority-score-cell" }, [
        el("div", { className: "priority-score-top" }, [
          el("strong", {
            className: "priority-total-score",
            text: formatScoreValue(item.priority_score),
          }),
          createPriorityBadge(item.priority_level),
        ]),
        createScoreBreakdownCell(item),
      ]);

      const tr = el("tr", { "data-issue-id": String(item.issue_id) }, [
        el("td", { className: "priority-rank-cell" }, rankChildren),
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
        el("td", {}, [createStatusBadge(item.status)]),
        el("td", {}, [scoreSummaryCell]),
        el("td", {}, [el("div", { className: "table-actions priority-row-actions" }, [inspectBtn, mapLink])]),
      ]);
      if (tbodyEl) tbodyEl.appendChild(tr);

      // Mobil kart görünümü (<768px)
      const mobileInspectBtn = el(
        "button",
        {
          type: "button",
          className: "btn btn-primary btn-sm",
          onClick: () => openDetail(item.issue_id, mobileInspectBtn),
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

      const rankLabel = isFilteredOrReversed
        ? `Genel #${item.globalRank} · Liste ${filteredRank}.`
        : `Sıra #${item.globalRank}`;

      const card = el("article", { className: "my-issue-mobile-card", "data-issue-id": String(item.issue_id) }, [
        el("div", { className: "issue-card-top" }, [
          el("span", { className: "detail-drawer-id", text: `${rankLabel} · #${item.issue_id}` }),
          el("strong", {
            className: "priority-total-score",
            text: `${formatScoreValue(item.priority_score)} / ${THEORETICAL_MAX_SCORE}`,
          }),
        ]),
        el("div", { className: "badge-row" }, mobileBadges),
        el("h3", { className: "my-issue-mobile-title", text: item.title }),
        el("div", {
          className: "text-xs text-muted",
          text: `${item.category_name || item.category_code} · ${buildingText}`,
        }),
        createScoreBreakdownCell(item),
        el("div", { className: "my-issue-mobile-actions" }, [mobileInspectBtn, mobileMapLink]),
      ]);
      if (cardsEl) cardsEl.appendChild(card);
    });

    highlightSelectedRows();
  };

  const resetFilters = () => {
    state.priorityLevel = "";
    state.categoryCode = "";
    state.status = "";
    state.buildingId = "";
    state.search = "";
    state.sort = "score_desc";
    state.page = 1;
    renderList();
  };

  const loadPriorityData = async () => {
    if (loadController) {
      loadController.abort();
    }
    const seq = ++loadSeq;
    const controller = new AbortController();
    loadController = controller;

    renderAlert(alertEl, "info", "");
    syncSyntheticUi();
    showLoadingState();

    const synthParam = state.includeSynthetic ? "true" : "false";
    try {
      const data = await apiRequest(`/api/admin/priority?include_synthetic=${synthParam}`, {
        signal: controller.signal,
      });
      if (seq !== loadSeq) return;

      const rawItems = Array.isArray(data && data.items) ? data.items : [];
      // API'nin deterministik sıralaması üzerinden değişmez Genel Öncelik Sırası atanır
      state.allItems = rawItems.map((it, index) => ({
        ...it,
        globalRank: index + 1,
      }));

      populateFilterOptions();
      renderKpis();
      renderList();
    } catch (err) {
      if (err && err.name === "AbortError") return;
      if (seq !== loadSeq) return;
      state.allItems = [];
      renderKpis();
      showErrorState(
        (err && err.message) || "Bakım önceliği verileri yüklenirken bir ağ hatası oluştu."
      );
    }
  };

  // Olay bağlamaları
  if (syntheticToggleBtn) {
    syntheticToggleBtn.addEventListener("click", () => {
      state.includeSynthetic = !state.includeSynthetic;
      state.page = 1;
      syncSyntheticUi();
      syncUrl();
      loadPriorityData();
    });
  }

  kpiCards.forEach((btn) => {
    btn.addEventListener("click", () => {
      const targetLevel = btn.getAttribute("data-priority-card") || "";
      state.priorityLevel = state.priorityLevel === targetLevel ? "" : targetLevel;
      state.page = 1;
      renderList();
    });
  });

  if (filterForm) {
    filterForm.addEventListener("submit", (evt) => evt.preventDefault());
  }
  if (filterToggleBtn && filterForm) {
    filterToggleBtn.addEventListener("click", () => {
      const willOpen = filterForm.hidden;
      filterForm.hidden = !willOpen;
      filterToggleBtn.setAttribute("aria-expanded", String(willOpen));
    });
  }
  if (catSel) {
    catSel.addEventListener("change", () => {
      state.categoryCode = catSel.value;
      state.page = 1;
      renderList();
    });
  }
  if (statusSel) {
    statusSel.addEventListener("change", () => {
      state.status = statusSel.value;
      state.page = 1;
      renderList();
    });
  }
  if (buildingSel) {
    buildingSel.addEventListener("change", () => {
      state.buildingId = buildingSel.value;
      state.page = 1;
      renderList();
    });
  }
  if (searchInput) {
    searchInput.addEventListener("input", () => {
      state.search = searchInput.value;
      state.page = 1;
      renderList();
    });
  }
  if (sortSel) {
    sortSel.addEventListener("change", () => {
      state.sort = sortSel.value === "score_asc" ? "score_asc" : "score_desc";
      state.page = 1;
      renderList();
    });
  }
  if (resetBtn) {
    resetBtn.addEventListener("click", resetFilters);
  }
  if (prevBtn) {
    prevBtn.addEventListener("click", () => {
      if (state.page > 1) {
        state.page -= 1;
        renderList();
      }
    });
  }
  if (nextBtn) {
    nextBtn.addEventListener("click", () => {
      state.page += 1;
      renderList();
    });
  }

  detailPanel = createIssueDetailPanel({
    drawerEl,
    getSession: getCachedSession,
    mode: "admin",
    onClose: () => {
      if (drawerBackdropEl) drawerBackdropEl.hidden = true;
      state.selectedIssueId = null;
      highlightSelectedRows();
    },
    onFocusIssue: (issue) => {
      if (issue && issue.id) {
        window.location.href = buildAnalysisPriorityUrl(issue.id);
      }
    },
    onStatusUpdated: () => {
      // Yakın komşuluk skorları da etkilenebileceği için tüm öncelik listesi yeniden yüklenir
      showToast("Bildirim durumu güncellendi.", "success");
      loadPriorityData();
    },
  });

  if (drawerBackdropEl) {
    drawerBackdropEl.addEventListener("click", () => detailPanel.close());
  }

  // Kampüs kategori/bina metadata'sını arka planda yükle (hata olsa da öncelik ekranı çalışır)
  try {
    const cfg = await fetchCampusConfig();
    state.configCategories = Array.isArray(cfg.categories) ? cfg.categories : [];
    state.configBuildings = Array.isArray(cfg.named_buildings) ? cfg.named_buildings : [];
  } catch (_err) {
    state.configCategories = [];
    state.configBuildings = [];
  }

  syncSyntheticUi();
  syncFilterControls();
  await loadPriorityData();
}

initAdminPriorityPage();
