/**
 * Kampüs360 — Öğrenci Kampüs Haritası Sayfası (/harita)
 * Aşama 6.3.1 + 6.3.2 + 6.3.3: Canlı harita, katman yönetimi, konum seçimi ve sorun bildirme,
 * /api/issues kalıcı harita işaretçileri, canlı liste ve filtreleme, detay çekmecesi ve destekleme.
 */

import { initShell } from "./shell.js";
import { apiRequest } from "../core/api.js";
import { getCachedSession } from "../core/auth.js";
import { ROUTES } from "../core/constants.js";
import {
  createIcon,
  createSkeletonCards,
  createStatusBadge,
  el,
  formatDateTr,
  showToast,
} from "../components/ui.js";
import { createIssueDetailPanel } from "../components/issue-detail.js";
import { fetchCampusConfig } from "../map/campus-config.js";
import { createCampusMap } from "../map/campus-map.js";
import { fetchWmsBuildingFeatureInfo } from "../map/geoserver-layers.js";
import { mountLayerPanel, mountMapLegend } from "../map/layer-panel.js";
import { createLocationPicker } from "../map/location-picker.js";
import { createIssueReportController } from "../map/issue-report.js";
import { createIssuesLayerController } from "../map/issues-layer.js";

const PAGE_SIZE = 50;

function populateCategoryOptions(selectEl, categories) {
  if (!selectEl || !Array.isArray(categories)) return;
  selectEl.textContent = "";
  selectEl.appendChild(el("option", { value: "", text: "Tümü" }));
  categories.forEach((cat) => {
    selectEl.appendChild(el("option", { value: cat.code, text: cat.name }));
  });
}

function populateBuildingOptions(selectEl, namedBuildings) {
  if (!selectEl || !Array.isArray(namedBuildings)) return;
  selectEl.textContent = "";
  selectEl.appendChild(el("option", { value: "", text: "Tüm binalar ve açık alanlar" }));
  namedBuildings.forEach((b) => {
    selectEl.appendChild(el("option", { value: String(b.id), text: b.name }));
  });
}

function formatCardBuilding(building) {
  if (!building) return "Kampüs açık alanı";
  const name = typeof building.name === "string" ? building.name.trim() : "";
  return name || "İsimsiz bina";
}

function setMobileWorkspaceView(targetView, campusMap) {
  const workspace = document.querySelector("[data-mobile-view]");
  if (!workspace) return;
  workspace.setAttribute("data-mobile-view", targetView);

  document.querySelectorAll("[data-switch-view]").forEach((btn) => {
    const active = btn.getAttribute("data-switch-view") === targetView;
    btn.classList.toggle("btn-primary", active);
    btn.classList.toggle("btn-secondary", !active);
    btn.setAttribute("aria-pressed", String(active));
  });

  if (targetView === "map" && campusMap) {
    requestAnimationFrame(() => campusMap.updateSize());
  }
}

async function initMapPage() {
  await initShell();

  const mapEl = document.getElementById("campus-map");
  const scaleTargetEl = document.getElementById("map-scale-target");
  const legendEl = document.getElementById("map-legend");
  const layerPanelEl = document.getElementById("map-layer-panel");
  const detailDrawerEl = document.getElementById("issue-detail-drawer");
  const buildingInfoEl = document.getElementById("map-building-info");
  const layersBtn = document.getElementById("btn-map-layers");
  const zoomInBtn = document.getElementById("btn-map-zoom-in");
  const zoomOutBtn = document.getElementById("btn-map-zoom-out");
  const resetBtn = document.getElementById("btn-map-reset");
  const loadingPill = document.getElementById("map-loading-pill");
  const osmOfflinePill = document.getElementById("map-osm-offline-pill");
  const errorPill = document.getElementById("map-error-pill");
  const errorTextEl = document.getElementById("map-error-text");
  const retryBtn = document.getElementById("map-retry-btn");

  const workspaceEl = document.getElementById("main-content");
  const sidebarCollapseBtn = document.getElementById("btn-sidebar-collapse");
  const sidebarExpandBtn = document.getElementById("btn-sidebar-expand");
  const locateBtn = document.getElementById("btn-map-locate");

  const searchFilterInput = document.getElementById("map-filter-search");
  const filterToggleBtn = document.getElementById("map-filter-toggle-btn");
  const filterCountBadge = document.getElementById("map-filter-count");
  const filtersPanelEl = document.getElementById("map-filters-panel");
  const quickStatusTabs = document.querySelectorAll("[data-map-quick-status]");

  const categorySelect = document.getElementById("map-filter-category");
  const statusSelect = document.getElementById("map-filter-status");
  const buildingSelect = document.getElementById("map-filter-building");
  const filterResetBtn = document.getElementById("map-filter-reset");
  const scopeTextEl = document.getElementById("issues-scope-text");
  const listContainerEl = document.getElementById("issues-list-container");
  const paginationEl = document.getElementById("issues-pagination");
  const prevPageBtn = document.getElementById("issues-prev-btn");
  const nextPageBtn = document.getElementById("issues-next-btn");
  const pageLabelEl = document.getElementById("issues-page-label");

  const listViewEl = document.getElementById("sidebar-list-view");
  const reportViewEl = document.getElementById("sidebar-report-view");
  const pickBannerEl = document.getElementById("map-pick-banner");
  const pickBannerTextEl = document.getElementById("map-pick-banner-text");
  const pickBannerDoneBtn = document.getElementById("map-pick-banner-done");
  const pickBannerCancelBtn = document.getElementById("map-pick-banner-cancel");
  const mobileListLabel = document.getElementById("mobile-list-switch-label");

  if (!mapEl) return;

  mountMapLegend(legendEl);

  let campusMap = null;
  let locationPicker = null;
  let issuesLayer = null;
  let reportController = null;
  let detailPanel = null;

  const filterState = {
    category_code: "",
    status: "",
    building_id: "",
    offset: 0,
  };
  let currentIssues = [];
  let totalCount = 0;
  let hasNextPage = false;
  let searchQuery = "";
  let listSeq = 0;
  let listAbortController = null;
  let buildingInfoAbort = null;

  const hideBuildingInfo = () => {
    if (buildingInfoAbort) {
      buildingInfoAbort.abort();
      buildingInfoAbort = null;
    }
    if (buildingInfoEl) {
      buildingInfoEl.hidden = true;
      buildingInfoEl.textContent = "";
    }
  };

  const renderBuildingInfo = (info) => {
    if (!buildingInfoEl || !info) return;
    const titleText = info.name || (info.id ? `İsimsiz OSM binası (#${info.id})` : "Kampüs binası");
    const metaParts = [];
    if (info.building_type) metaParts.push(`Tür: ${info.building_type}`);
    if (info.osm_id) metaParts.push(`OSM #${info.osm_id}`);

    const closeBtn = el(
      "button",
      {
        type: "button",
        className: "map-building-info-close",
        "aria-label": "Bina bilgisini kapat",
        onClick: hideBuildingInfo,
      },
      [createIcon("x", "icon icon-sm")]
    );

    const children = [
      el("div", { className: "map-building-info-head" }, [
        el("span", { className: "map-building-info-tag", text: "GeoServer WMS GetFeatureInfo" }),
        closeBtn,
      ]),
      el("strong", { className: "map-building-info-title", text: titleText }),
    ];

    if (metaParts.length > 0) {
      children.push(el("span", { className: "map-building-info-meta", text: metaParts.join(" · ") }));
    }

    const canFilterBuilding =
      info.id !== null &&
      buildingSelect &&
      Array.from(buildingSelect.options).some((opt) => opt.value === String(info.id));

    if (canFilterBuilding) {
      children.push(
        el("button", {
          type: "button",
          className: "btn btn-secondary btn-sm map-building-info-btn",
          text: "Bu binayı filtrele",
          onClick: () => {
            buildingSelect.value = String(info.id);
            filterState.building_id = String(info.id);
            filterState.offset = 0;
            loadIssues();
          },
        })
      );
    }

    buildingInfoEl.textContent = "";
    buildingInfoEl.append(...children);
    buildingInfoEl.hidden = false;
  };

  const setError = (message) => {
    if (!errorPill || !errorTextEl) return;
    if (message) {
      errorTextEl.textContent = message;
      errorPill.hidden = false;
    } else {
      errorPill.hidden = true;
    }
  };

  const hasActiveFilters = () =>
    Boolean(
      filterState.category_code ||
        filterState.status ||
        filterState.building_id ||
        searchQuery.trim()
    );

  const syncFilterBadgesAndTabs = () => {
    quickStatusTabs.forEach((tab) => {
      const val = tab.getAttribute("data-map-quick-status") || "";
      const active = val === filterState.status;
      tab.classList.toggle("is-active", active);
      tab.setAttribute("aria-selected", String(active));
    });
    if (filterCountBadge) {
      const advCount = [
        filterState.category_code,
        filterState.building_id,
        filterState.status && !["", "open", "resolved"].includes(filterState.status)
          ? filterState.status
          : "",
      ].filter(Boolean).length;
      filterCountBadge.textContent = String(advCount);
      filterCountBadge.hidden = advCount === 0;
    }
  };

  const highlightListCard = (issueId, { scroll = false } = {}) => {
    if (!listContainerEl) return;
    const targetId = issueId === null || issueId === undefined ? "" : String(issueId);
    listContainerEl.querySelectorAll(".issue-card").forEach((card) => {
      const active = card.getAttribute("data-issue-id") === targetId;
      card.classList.toggle("is-selected", active);
      card.setAttribute("aria-current", active ? "true" : "false");
      if (active && scroll) {
        card.scrollIntoView({ block: "nearest", behavior: "smooth" });
      }
    });
  };

  const openIssueDetail = (issueId, { focusMap = false, scrollList = false, triggerEl = null } = {}) => {
    const id = Number(issueId);
    if (!Number.isInteger(id) || id <= 0) return;

    hideBuildingInfo();
    if (issuesLayer) {
      issuesLayer.setSelectedIssue(id, { focus: focusMap });
    }
    highlightListCard(id, { scroll: scrollList });

    if (detailPanel) {
      detailPanel.open(id, { triggerEl });
    }
  };

  const renderIssueListLoading = () => {
    if (!listContainerEl) return;
    listContainerEl.textContent = "";
    listContainerEl.append(...createSkeletonCards(4));
  };

  const renderIssueListError = (message) => {
    if (!listContainerEl) return;
    listContainerEl.textContent = "";
    const retry = el("button", {
      type: "button",
      className: "btn btn-secondary btn-sm",
      text: "Tekrar Dene",
      onClick: () => loadIssues(),
    });
    listContainerEl.appendChild(
      el("div", { className: "list-state-box list-state-box--error", role: "alert" }, [
        createIcon("circle-x", "icon icon-sm"),
        el("p", { className: "text-sm", style: "margin: 0;", text: message }),
        retry,
      ])
    );
  };

  const getVisibleIssues = () => {
    const q = searchQuery.trim().toLocaleLowerCase("tr");
    if (!q) return currentIssues;
    return currentIssues.filter((it) => {
      const titleHit = (it.title || "").toLocaleLowerCase("tr").includes(q);
      const bName = it.building && it.building.name ? it.building.name : "";
      const bHit = bName.toLocaleLowerCase("tr").includes(q);
      return titleHit || bHit;
    });
  };

  const renderIssueList = () => {
    if (!listContainerEl) return;
    listContainerEl.textContent = "";

    syncFilterBadgesAndTabs();
    const visibleIssues = getVisibleIssues();
    const activeSelectedId = detailPanel ? detailPanel.getCurrentIssueId() : null;

    if (filterResetBtn) {
      filterResetBtn.hidden = !hasActiveFilters();
    }

    // R-09: API'nin döndürdüğü gerçek total_count ve geçerli sayfa aralığı gösterilir
    if (scopeTextEl) {
      if (totalCount === 0 || visibleIssues.length === 0) {
        scopeTextEl.textContent = hasActiveFilters()
          ? "Bu filtrelere uygun bildirim bulunamadı."
          : "Henüz kayıtlı bildirim bulunmuyor.";
      } else if (searchQuery.trim()) {
        scopeTextEl.textContent = `Arama: ${visibleIssues.length} / ${currentIssues.length} bildirim`;
      } else {
        const startIdx = filterState.offset + 1;
        const endIdx = filterState.offset + currentIssues.length;
        if (filterState.offset === 0 && endIdx >= totalCount) {
          scopeTextEl.textContent = `Gösterilen: ${startIdx}–${endIdx} / Toplam ${totalCount} bildirim`;
        } else {
          scopeTextEl.textContent = `Gösterilen: ${startIdx}–${endIdx} / Toplam ${totalCount} bildirim (harita bu sayfayı yansıtır)`;
        }
      }
    }

    if (paginationEl) {
      const totalPages = Math.max(1, Math.ceil(totalCount / PAGE_SIZE));
      const showPagination = totalCount > PAGE_SIZE || filterState.offset > 0;
      paginationEl.hidden = !showPagination;
      if (showPagination) {
        const pageNum = Math.floor(filterState.offset / PAGE_SIZE) + 1;
        if (pageLabelEl) pageLabelEl.textContent = `Sayfa ${pageNum} / ${totalPages}`;
        if (prevPageBtn) prevPageBtn.disabled = filterState.offset <= 0;
        if (nextPageBtn) nextPageBtn.disabled = !hasNextPage;
      }
    }

    if (visibleIssues.length === 0) {
      const children = [
        createIcon("clipboard-list", "icon"),
        el("p", {
          className: "empty-state-title",
          text: hasActiveFilters()
            ? "Bu filtrelere uygun bildirim bulunamadı"
            : "Henüz kayıtlı kampüs bildirimi yok",
        }),
        el("p", {
          className: "text-xs",
          style: "margin: 0;",
          text: hasActiveFilters()
            ? "Farklı kategori, durum veya arama ifadesi deneyebilirsiniz."
            : "Kampüste gördüğünüz ilk fiziksel sorunu bildirmek için üst çubuktaki Sorun Bildir düğmesini kullanabilirsiniz.",
        }),
      ];
      if (hasActiveFilters()) {
        children.push(
          el("button", {
            type: "button",
            className: "btn btn-secondary btn-sm",
            style: "margin-top: 10px;",
            text: "Filtreleri Temizle",
            onClick: resetFilters,
          })
        );
      } else {
        children.push(
          el("button", {
            type: "button",
            className: "btn btn-primary btn-sm",
            style: "margin-top: 10px;",
            text: "İlk Sorunu Bildir",
            onClick: openReportFlow,
          })
        );
      }
      listContainerEl.appendChild(el("div", { className: "empty-state" }, children));
      return;
    }

    visibleIssues.forEach((issue) => {
      const isSelected = activeSelectedId !== null && Number(issue.id) === Number(activeSelectedId);
      const cardBtn = el(
        "button",
        {
          type: "button",
          className: isSelected ? "issue-card is-selected" : "issue-card",
          "data-issue-id": String(issue.id),
          "aria-current": isSelected ? "true" : "false",
          onClick: () => {
            openIssueDetail(issue.id, { focusMap: true, scrollList: false, triggerEl: cardBtn });
            if (window.matchMedia && window.matchMedia("(max-width: 767px)").matches) {
              setMobileWorkspaceView("map", campusMap);
            }
          },
        },
        [
          el("div", { className: "issue-card-top" }, [
            el("span", { className: "issue-card-cat" }, [
              el("span", {
                className: "detail-category-dot",
                style: issue.category && issue.category.color_hex
                  ? `background-color: ${issue.category.color_hex};`
                  : undefined,
                "aria-hidden": "true",
              }),
              el("span", { text: (issue.category && issue.category.name) || "Diğer" }),
            ]),
            createStatusBadge(issue.status),
          ]),
          el("h3", { className: "issue-card-title", text: issue.title }),
          el("div", { className: "issue-card-meta" }, [
            el("span", { className: "issue-card-meta-item" }, [
              createIcon("building", "icon icon-sm"),
              el("span", { text: formatCardBuilding(issue.building) }),
            ]),
          ]),
          el("div", { className: "issue-card-footer" }, [
            el("span", { className: "issue-card-date", text: formatDateTr(issue.created_at) }),
            el("span", { className: "issue-card-support", "data-card-support": String(issue.id) }, [
              createIcon("thumbs-up", "icon icon-sm"),
              el("span", { text: String(Number(issue.support_count) || 0) }),
            ]),
          ]),
        ]
      );
      listContainerEl.appendChild(cardBtn);
    });
  };

  const loadIssues = async ({ selectIssueId = null, focusSelected = false } = {}) => {
    if (listAbortController) {
      listAbortController.abort();
    }
    const seq = ++listSeq;
    const controller = new AbortController();
    listAbortController = controller;

    renderIssueListLoading();
    if (scopeTextEl) scopeTextEl.textContent = "Bildirimler yükleniyor...";

    const params = new URLSearchParams({
      limit: String(PAGE_SIZE),
      offset: String(filterState.offset),
    });
    if (filterState.category_code) params.set("category_code", filterState.category_code);
    if (filterState.status) params.set("status", filterState.status);
    if (filterState.building_id) params.set("building_id", filterState.building_id);

    try {
      const data = await apiRequest(`/api/issues?${params.toString()}`, {
        signal: controller.signal,
      });
      if (seq !== listSeq) return;

      const rawList = Array.isArray(data && data.issues) ? data.issues : [];
      const parsedTotal =
        data && Number.isFinite(Number(data.total_count))
          ? Number(data.total_count)
          : filterState.offset + rawList.length;

      currentIssues = rawList;
      totalCount = Math.max(0, parsedTotal);
      hasNextPage = filterState.offset + currentIssues.length < totalCount;

      if (issuesLayer) {
        issuesLayer.setIssues(currentIssues);
      }
      renderIssueList();

      if (selectIssueId !== null) {
        openIssueDetail(selectIssueId, { focusMap: focusSelected, scrollList: true });
      }
    } catch (err) {
      if (err && err.name === "AbortError") return;
      if (seq !== listSeq) return;
      currentIssues = [];
      totalCount = 0;
      hasNextPage = false;
      if (issuesLayer) issuesLayer.setIssues([]);
      if (scopeTextEl) scopeTextEl.textContent = "Bildirimler alınamadı.";
      renderIssueListError(
        (err && err.message) || "Bildirim listesi yüklenirken bir sunucu hatası oluştu."
      );
    }
  };

  const resetFilters = () => {
    filterState.category_code = "";
    filterState.status = "";
    filterState.building_id = "";
    filterState.offset = 0;
    searchQuery = "";
    if (searchFilterInput) searchFilterInput.value = "";
    if (categorySelect) categorySelect.value = "";
    if (statusSelect) statusSelect.value = "";
    if (buildingSelect) buildingSelect.value = "";
    syncFilterBadgesAndTabs();
    loadIssues();
  };

  const setSidebarCollapsed = (collapsed) => {
    if (!workspaceEl) return;
    workspaceEl.classList.toggle("is-sidebar-collapsed", collapsed);
    if (sidebarCollapseBtn) sidebarCollapseBtn.setAttribute("aria-expanded", String(!collapsed));
    if (sidebarExpandBtn) sidebarExpandBtn.hidden = !collapsed;
    requestAnimationFrame(() => {
      if (campusMap) campusMap.updateSize();
    });
  };

  const openReportFlow = () => {
    const session = getCachedSession();
    if (!session || !session.authenticated) {
      window.location.assign(`${ROUTES.login}?next=${encodeURIComponent(ROUTES.map)}`);
      return;
    }
    if (!reportController) return;
    setSidebarCollapsed(false);
    hideBuildingInfo();
    if (detailPanel && detailPanel.isOpen()) {
      detailPanel.close();
    }
    if (mobileListLabel) mobileListLabel.textContent = "Sorun Formu";
    reportController.start();
  };

  if (sidebarCollapseBtn) {
    sidebarCollapseBtn.addEventListener("click", () => setSidebarCollapsed(true));
  }
  if (sidebarExpandBtn) {
    sidebarExpandBtn.addEventListener("click", () => setSidebarCollapsed(false));
  }
  if (filterToggleBtn && filtersPanelEl) {
    filterToggleBtn.addEventListener("click", () => {
      const willOpen = filtersPanelEl.hidden;
      filtersPanelEl.hidden = !willOpen;
      filterToggleBtn.setAttribute("aria-expanded", String(willOpen));
    });
  }
  if (searchFilterInput) {
    searchFilterInput.addEventListener("input", () => {
      searchQuery = searchFilterInput.value;
      renderIssueList();
    });
  }
  quickStatusTabs.forEach((tab) => {
    tab.addEventListener("click", () => {
      const nextStatus = tab.getAttribute("data-map-quick-status") || "";
      filterState.status = nextStatus;
      filterState.offset = 0;
      if (statusSelect) statusSelect.value = nextStatus;
      syncFilterBadgesAndTabs();
      loadIssues();
    });
  });
  window.addEventListener("kampus360:open-report", openReportFlow);

  if (categorySelect) {
    categorySelect.addEventListener("change", () => {
      filterState.category_code = categorySelect.value;
      filterState.offset = 0;
      loadIssues();
    });
  }
  if (statusSelect) {
    statusSelect.addEventListener("change", () => {
      filterState.status = statusSelect.value;
      filterState.offset = 0;
      loadIssues();
    });
  }
  if (buildingSelect) {
    buildingSelect.addEventListener("change", () => {
      filterState.building_id = buildingSelect.value;
      filterState.offset = 0;
      loadIssues();
    });
  }
  if (filterResetBtn) {
    filterResetBtn.addEventListener("click", resetFilters);
  }
  if (prevPageBtn) {
    prevPageBtn.addEventListener("click", () => {
      if (filterState.offset <= 0) return;
      filterState.offset = Math.max(0, filterState.offset - PAGE_SIZE);
      loadIssues();
    });
  }
  if (nextPageBtn) {
    nextPageBtn.addEventListener("click", () => {
      if (!hasNextPage) return;
      filterState.offset += PAGE_SIZE;
      loadIssues();
    });
  }

  const bootMap = async () => {
    setError("");
    if (loadingPill) loadingPill.hidden = false;

    try {
      const config = await fetchCampusConfig();
      populateCategoryOptions(categorySelect, config.categories);
      populateBuildingOptions(buildingSelect, config.named_buildings);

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

      locationPicker = createLocationPicker({
        campusMap,
        onPick: (coords) => {
          if (reportController) {
            reportController.handleLocationPicked(coords);
          }
        },
      });

      issuesLayer = createIssuesLayerController({
        campusMap,
        isPickingActive: () => Boolean(locationPicker && locationPicker.isPicking()),
        onSelectIssue: (issueId) => {
          openIssueDetail(issueId, { focusMap: false, scrollList: true });
        },
        onEmptyClick: async (evt) => {
          if (!campusMap) return;
          const buildingsLayer = campusMap.getLayer("buildings");
          if (!buildingsLayer || !buildingsLayer.getVisible()) {
            hideBuildingInfo();
            return;
          }
          if (buildingInfoAbort) buildingInfoAbort.abort();
          const controller = new AbortController();
          buildingInfoAbort = controller;
          const info = await fetchWmsBuildingFeatureInfo({
            buildingsLayer,
            coordinate: evt.coordinate,
            resolution: campusMap.view.getResolution(),
            signal: controller.signal,
          });
          if (controller.signal.aborted) return;
          if (info) {
            renderBuildingInfo(info);
          } else {
            hideBuildingInfo();
          }
        },
      });

      detailPanel = createIssueDetailPanel({
        drawerEl: detailDrawerEl,
        getSession: getCachedSession,
        mode: "map",
        onClose: () => {
          if (issuesLayer) issuesLayer.setSelectedIssue(null);
          highlightListCard(null);
        },
        onFocusIssue: (issue) => {
          if (issuesLayer && issue && issue.location) {
            issuesLayer.focusLonLat(Number(issue.location.lon), Number(issue.location.lat));
          }
        },
        onSupportChanged: ({ issueId, supported_by_me, support_count }) => {
          const item = currentIssues.find((it) => Number(it.id) === Number(issueId));
          if (item) {
            item.supported_by_me = supported_by_me;
            item.support_count = support_count;
          }
          const badge = listContainerEl
            ? listContainerEl.querySelector(`[data-card-support="${Number(issueId)}"] span`)
            : null;
          if (badge) {
            badge.textContent = String(Number(support_count) || 0);
          }
          if (reportController) {
            reportController.syncSimilarSupportCount(issueId, support_count);
          }
        },
        onIssueUpdated: async ({ issue }) => {
          showToast("Bildiriminiz güncellendi.", "success");
          if (issue && issue.id) {
            await loadIssues({ selectIssueId: issue.id, focusSelected: false });
          } else {
            await loadIssues();
          }
        },
        onIssueDeleted: async () => {
          showToast("Bildiriminiz kalıcı olarak silindi.", "success");
          await loadIssues();
        },
      });

      reportController = createIssueReportController({
        listViewEl,
        reportViewEl,
        pickBannerEl,
        pickBannerTextEl,
        pickBannerDoneBtn,
        pickBannerCancelBtn,
        locationPicker,
        categories: config.categories,
        onMobileViewSwitch: (view) => setMobileWorkspaceView(view, campusMap),
        onInspectSimilarIssue: (similarIssueId, triggerEl) => {
          // Form kapatılmadan ve veri kaybedilmeden sağ detay çekmecesinde mevcut kayıt açılır
          openIssueDetail(similarIssueId, { focusMap: true, scrollList: false, triggerEl });
        },
        onIssueCreated: async (issue) => {
          // Yeni bildirim aktif filtre nedeniyle gizlenmesin diye gerekirse filtreleri temizle
          const hiddenByFilter =
            (filterState.category_code &&
              issue.category &&
              filterState.category_code !== issue.category.code) ||
            (filterState.status && filterState.status !== issue.status) ||
            (filterState.building_id &&
              (!issue.building || String(issue.building.id) !== filterState.building_id));

          if (hiddenByFilter) {
            filterState.category_code = "";
            filterState.status = "";
            filterState.building_id = "";
            if (categorySelect) categorySelect.value = "";
            if (statusSelect) statusSelect.value = "";
            if (buildingSelect) buildingSelect.value = "";
          }
          filterState.offset = 0;

          // Liste ve issuesOverlay tek kaynaktan yenilenir (çift işaretçi oluşmaz) ve yeni detay açılır
          await loadIssues({ selectIssueId: issue.id, focusSelected: true });
        },
        onClose: () => {
          if (mobileListLabel) mobileListLabel.textContent = "Bildirim Listesi";
        },
      });

      if (zoomInBtn) zoomInBtn.addEventListener("click", () => campusMap.zoomIn());
      if (zoomOutBtn) zoomOutBtn.addEventListener("click", () => campusMap.zoomOut());
      if (resetBtn) resetBtn.addEventListener("click", () => campusMap.fitToCampus({ animate: true }));
      if (locateBtn) {
        locateBtn.addEventListener("click", () => {
          if (!navigator.geolocation) {
            showToast("Tarayıcınız konum servisini desteklemiyor.", "warning");
            return;
          }
          locateBtn.disabled = true;
          navigator.geolocation.getCurrentPosition(
            (pos) => {
              locateBtn.disabled = false;
              const coord3857 = window.ol.proj.fromLonLat([
                pos.coords.longitude,
                pos.coords.latitude,
              ]);
              const inside = window.ol.extent.containsCoordinate(
                campusMap.campusExtent3857,
                coord3857
              );
              const curZoom = Number(campusMap.view.getZoom()) || 16;
              campusMap.view.animate({
                center: coord3857,
                zoom: Math.max(curZoom, 17),
                duration: 240,
              });
              showToast(
                inside
                  ? "Mevcut konumunuza odaklanıldı."
                  : "Konumunuz kampüs alanı dışında görünüyor.",
                inside ? "success" : "warning"
              );
            },
            () => {
              locateBtn.disabled = false;
              showToast("Konum izni alınamadı veya konum doğrulanamadı.", "warning");
            },
            { enableHighAccuracy: true, timeout: 8000 }
          );
        });
      }

      document.querySelectorAll('[data-switch-view="map"]').forEach((btn) => {
        btn.addEventListener("click", () => {
          requestAnimationFrame(() => {
            if (campusMap) campusMap.updateSize();
          });
        });
      });

      window.__kampus360Map = campusMap;
      window.__kampus360Report = reportController;
      window.__kampus360IssuesLayer = issuesLayer;
      window.__kampus360Detail = detailPanel;

      const params = new URLSearchParams(window.location.search);
      const rawIssueParam = params.get("bildirim");
      const openReportParam = params.get("bildir") === "1";

      let deepLinkIssueId = null;
      if (rawIssueParam && /^\d+$/.test(rawIssueParam)) {
        const parsed = Number(rawIssueParam);
        if (Number.isSafeInteger(parsed) && parsed > 0) {
          deepLinkIssueId = parsed;
        }
      }

      if (openReportParam || rawIssueParam) {
        window.history.replaceState({}, "", ROUTES.map);
      }

      await loadIssues({
        selectIssueId: deepLinkIssueId,
        focusSelected: deepLinkIssueId !== null,
      });

      // Derin bağlantılı bildirim mevcut sayfada değilse de detayını aç ve konumuna odaklan
      if (deepLinkIssueId !== null && issuesLayer && !issuesLayer.focusIssue(deepLinkIssueId)) {
        try {
          const single = await apiRequest(`/api/issues/${deepLinkIssueId}`);
          if (single && single.issue && single.issue.location) {
            issuesLayer.focusLonLat(
              Number(single.issue.location.lon),
              Number(single.issue.location.lat)
            );
          }
        } catch {
          // Detay paneli hata mesajını zaten gösterir
        }
      }

      if (openReportParam) {
        openReportFlow();
      }
    } catch (err) {
      if (loadingPill) loadingPill.hidden = true;
      setError(
        (err && err.message) ||
          "Kampüs harita yapılandırması yüklenemedi. Lütfen tekrar deneyin."
      );
      renderIssueListError("Kampüs yapılandırması alınamadığı için bildirimler yüklenemedi.");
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
