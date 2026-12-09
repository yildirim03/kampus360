/**
 * Kampüs360 — Yönetici Bildirim Yönetimi Sayfası (/yonetim/bildirimler)
 * Aşama 6.4: Çoklu filtreli ve sayfalı bildirim yönetimi, sentetik veri kapsam kontrolü,
 * ortak detay paneli üzerinden durum güncelleme ve anında senkronizasyon.
 */

import { initShell } from "./shell.js";
import { apiRequest } from "../core/api.js";
import { getCachedSession } from "../core/auth.js";
import { ISSUE_STATUSES } from "../core/constants.js";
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

const PAGE_SIZE = 20;
const VALID_SORTS = new Set(["newest", "oldest"]);

function populateCategoryOptions(selectEl, categories) {
  if (!selectEl || !Array.isArray(categories)) return;
  const previous = selectEl.value;
  selectEl.textContent = "";
  selectEl.appendChild(el("option", { value: "", text: "Tüm kategoriler" }));
  categories.forEach((cat) => {
    selectEl.appendChild(el("option", { value: cat.code, text: cat.name }));
  });
  if (previous) selectEl.value = previous;
}

function populateBuildingOptions(selectEl, namedBuildings) {
  if (!selectEl || !Array.isArray(namedBuildings)) return;
  const previous = selectEl.value;
  selectEl.textContent = "";
  selectEl.appendChild(el("option", { value: "", text: "Tüm binalar" }));
  namedBuildings.forEach((b) => {
    selectEl.appendChild(el("option", { value: String(b.id), text: b.name }));
  });
  if (previous) selectEl.value = previous;
}

function formatBuildingName(buildingId, buildingName) {
  if (!buildingId) return "Kampüs açık alanı";
  const name = typeof buildingName === "string" ? buildingName.trim() : "";
  return name || "İsimsiz bina";
}

function readInitialStateFromUrl() {
  const params = new URLSearchParams(window.location.search);
  const rawStatus = (params.get("status") || "").trim();
  const rawCategory = (params.get("category_code") || "").trim();
  const rawBuilding = (params.get("building_id") || "").trim();
  const rawFrom = (params.get("date_from") || "").trim();
  const rawTo = (params.get("date_to") || "").trim();
  const rawSort = (params.get("sort") || "newest").trim().toLowerCase();
  const rawSynth = (params.get("include_synthetic") || "").trim().toLowerCase();

  return {
    status: ISSUE_STATUSES[rawStatus] ? rawStatus : "",
    category_code: rawCategory,
    building_id: /^\d+$/.test(rawBuilding) ? rawBuilding : "",
    date_from: /^\d{4}-\d{2}-\d{2}$/.test(rawFrom) ? rawFrom : "",
    date_to: /^\d{4}-\d{2}-\d{2}$/.test(rawTo) ? rawTo : "",
    sort: VALID_SORTS.has(rawSort) ? rawSort : "newest",
    include_synthetic: rawSynth === "1" || rawSynth === "true" || rawSynth === "yes",
    offset: 0,
  };
}

async function initAdminIssuesPage() {
  const session = await initShell();
  if (!session || !session.authenticated || !session.user || session.user.role !== "admin") {
    return;
  }

  const syntheticToggleBtn = document.getElementById("admin-synthetic-toggle");
  const syntheticLabelEl = document.getElementById("admin-synthetic-label");
  const syntheticBannerEl = document.getElementById("admin-synthetic-banner");

  const statusTabs = document.querySelectorAll("[data-status-tab]");
  const searchInput = document.getElementById("adm-f-search");
  const filterPanelEl = document.getElementById("admin-issues-filters");
  const filterToggleBtn = document.getElementById("adm-filter-toggle-btn");
  const filterCountBadge = document.getElementById("adm-filter-count");

  const statusSelect = document.getElementById("adm-f-status");
  const categorySelect = document.getElementById("adm-f-category");
  const buildingSelect = document.getElementById("adm-f-building");
  const dateFromInput = document.getElementById("adm-f-from");
  const dateToInput = document.getElementById("adm-f-to");
  const sortSelect = document.getElementById("adm-f-sort");
  const resetBtn = document.getElementById("adm-f-reset");

  const alertEl = document.getElementById("admin-issues-alert");
  const scopeEl = document.getElementById("admin-issues-scope");
  const paginationEl = document.getElementById("admin-issues-pagination");
  const prevBtn = document.getElementById("admin-prev-btn");
  const nextBtn = document.getElementById("admin-next-btn");
  const pageLabelEl = document.getElementById("admin-page-label");
  const exportMenuBtn = document.getElementById("adm-export-menu-btn");
  const exportMenuEl = document.getElementById("adm-export-menu");
  const exportDropdownEl = document.getElementById("adm-export-dropdown");
  const exportCsvBtn = document.getElementById("adm-export-csv");
  const exportGeoJsonBtn = document.getElementById("adm-export-geojson");

  const stateEl = document.getElementById("admin-issues-state");
  const tableWrapEl = document.getElementById("admin-issues-table-wrap");
  const tbodyEl = document.getElementById("admin-issues-tbody");
  const cardsEl = document.getElementById("admin-issues-cards");
  const drawerEl = document.getElementById("admin-issues-detail-drawer");
  const drawerBackdropEl = document.getElementById("admin-issues-drawer-backdrop");

  const filterState = readInitialStateFromUrl();
  let searchQuery = "";
  let currentIssues = [];
  let totalCount = 0;
  let loadSeq = 0;
  let loadController = null;
  let detailPanel = null;

  const hasActiveFilters = () =>
    Boolean(
      filterState.status ||
        filterState.category_code ||
        filterState.building_id ||
        filterState.date_from ||
        filterState.date_to ||
        searchQuery.trim()
    );

  const countAdvancedFilters = () => {
    let n = 0;
    if (filterState.category_code) n += 1;
    if (filterState.building_id) n += 1;
    if (filterState.date_from) n += 1;
    if (filterState.date_to) n += 1;
    if (filterState.sort && filterState.sort !== "newest") n += 1;
    return n;
  };

  const syncUrlFromState = () => {
    const q = new URLSearchParams();
    if (filterState.status) q.set("status", filterState.status);
    if (filterState.category_code) q.set("category_code", filterState.category_code);
    if (filterState.building_id) q.set("building_id", filterState.building_id);
    if (filterState.date_from) q.set("date_from", filterState.date_from);
    if (filterState.date_to) q.set("date_to", filterState.date_to);
    if (filterState.sort && filterState.sort !== "newest") q.set("sort", filterState.sort);
    if (filterState.include_synthetic) q.set("include_synthetic", "true");
    const qs = q.toString();
    window.history.replaceState({}, "", qs ? `${window.location.pathname}?${qs}` : window.location.pathname);
  };

  const syncControlsFromState = () => {
    if (statusSelect) statusSelect.value = filterState.status;
    if (categorySelect) categorySelect.value = filterState.category_code;
    if (buildingSelect) buildingSelect.value = filterState.building_id;
    if (dateFromInput) dateFromInput.value = filterState.date_from;
    if (dateToInput) dateToInput.value = filterState.date_to;
    if (sortSelect) sortSelect.value = filterState.sort;

    if (syntheticToggleBtn) {
      syntheticToggleBtn.setAttribute("aria-pressed", String(filterState.include_synthetic));
      syntheticToggleBtn.classList.toggle("scope-pill--synthetic", filterState.include_synthetic);
    }
    if (syntheticLabelEl) {
      syntheticLabelEl.textContent = filterState.include_synthetic
        ? "Kapsam: Gerçek + Test"
        : "Kapsam: Gerçek";
    }
    if (syntheticBannerEl) {
      syntheticBannerEl.hidden = !filterState.include_synthetic;
    }
    statusTabs.forEach((tab) => {
      const val = tab.getAttribute("data-status-tab") || "";
      const active = val === filterState.status;
      tab.classList.toggle("is-active", active);
      tab.setAttribute("aria-selected", String(active));
    });
    if (filterCountBadge) {
      const adv = countAdvancedFilters();
      filterCountBadge.textContent = String(adv);
      filterCountBadge.hidden = adv === 0;
    }
  };

  const highlightSelection = (issueId) => {
    const target = issueId === null || issueId === undefined ? "" : String(issueId);
    if (tbodyEl) {
      tbodyEl.querySelectorAll("tr[data-issue-id]").forEach((row) => {
        row.classList.toggle("is-selected-row", row.getAttribute("data-issue-id") === target);
      });
    }
    if (cardsEl) {
      cardsEl.querySelectorAll("[data-issue-id]").forEach((card) => {
        card.classList.toggle("is-selected", card.getAttribute("data-issue-id") === target);
      });
    }
  };

  const openDetail = (issueId, triggerEl = null) => {
    if (!detailPanel) return;
    highlightSelection(issueId);
    if (drawerBackdropEl) drawerBackdropEl.hidden = false;
    detailPanel.open(issueId, { triggerEl });
  };

  const showLoadingState = () => {
    if (stateEl) stateEl.hidden = true;
    if (cardsEl) cardsEl.hidden = true;
    if (tableWrapEl && tbodyEl) {
      tableWrapEl.hidden = false;
      tbodyEl.textContent = "";
      tbodyEl.append(...createSkeletonRows(5, 7));
    }
  };

  const showErrorState = (message) => {
    if (tableWrapEl) tableWrapEl.hidden = true;
    if (cardsEl) cardsEl.hidden = true;
    if (!stateEl) return;
    stateEl.hidden = false;
    stateEl.className = "list-state-box list-state-box--error";
    stateEl.textContent = "";
    stateEl.append(
      createIcon("circle-x", "icon icon-sm"),
      el("p", { className: "text-sm", style: "margin: 0;", text: message }),
      el("button", {
        type: "button",
        className: "btn btn-secondary btn-sm",
        text: "Tekrar Dene",
        onClick: () => loadIssues(),
      })
    );
  };

  const getVisibleIssues = () => {
    const q = searchQuery.trim().toLocaleLowerCase("tr");
    if (!q) return currentIssues;
    const numeric = q.replace(/^#/, "");
    return currentIssues.filter((it) => {
      const titleHit = (it.title || "").toLocaleLowerCase("tr").includes(q);
      const idHit = numeric.length > 0 && String(it.id).includes(numeric);
      return titleHit || idHit;
    });
  };

  const renderIssues = () => {
    const visibleIssues = getVisibleIssues();
    const selectedId = detailPanel ? detailPanel.getCurrentIssueId() : null;
    const scopeSuffix = filterState.include_synthetic
      ? "Gerçek + sentetik kapsam"
      : "Yalnızca gerçek kayıtlar";

    if (scopeEl) {
      if (totalCount === 0 || visibleIssues.length === 0) {
        scopeEl.textContent = hasActiveFilters()
          ? `Bu filtrelere uygun bildirim bulunamadı (${scopeSuffix}).`
          : `Henüz kayıtlı bildirim bulunmuyor (${scopeSuffix}).`;
      } else if (searchQuery.trim()) {
        scopeEl.textContent = `Arama sonucu: ${visibleIssues.length} / ${currentIssues.length} kayıt · ${scopeSuffix}`;
      } else {
        const startIdx = filterState.offset + 1;
        const endIdx = filterState.offset + currentIssues.length;
        scopeEl.textContent = `Gösterilen: ${startIdx}–${endIdx} / Toplam ${totalCount} bildirim · ${scopeSuffix}`;
      }
    }

    if (paginationEl) {
      const totalPages = Math.max(1, Math.ceil(totalCount / PAGE_SIZE));
      const pageNum = Math.floor(filterState.offset / PAGE_SIZE) + 1;
      const showPagination = totalCount > PAGE_SIZE || filterState.offset > 0;
      paginationEl.hidden = !showPagination;
      if (showPagination) {
        if (pageLabelEl) pageLabelEl.textContent = `Sayfa ${pageNum} / ${totalPages}`;
        if (prevBtn) prevBtn.disabled = filterState.offset <= 0;
        if (nextBtn) nextBtn.disabled = filterState.offset + currentIssues.length >= totalCount;
      }
    }

    if (visibleIssues.length === 0) {
      if (tbodyEl) tbodyEl.textContent = "";
      if (cardsEl) cardsEl.textContent = "";
      if (tableWrapEl) tableWrapEl.hidden = true;
      if (cardsEl) cardsEl.hidden = true;
      if (stateEl) {
        stateEl.hidden = false;
        stateEl.className = "empty-state";
        stateEl.textContent = "";
        const emptyChildren = [
          createIcon("clipboard-list", "icon"),
          el("p", {
            className: "empty-state-title",
            text: hasActiveFilters()
              ? "Seçilen filtrelere uygun bildirim bulunamadı"
              : "Bu kapsamda kayıtlı bildirim yok",
          }),
          el("p", {
            className: "text-xs",
            style: "margin: 0;",
            text: hasActiveFilters()
              ? "Filtre koşullarını gevşetebilir veya tüm filtreleri temizleyebilirsiniz."
              : "Öğrenciler yeni sorun bildirdiğinde kayıtlar bu tabloda listelenir.",
          }),
        ];
        if (hasActiveFilters()) {
          emptyChildren.push(
            el("button", {
              type: "button",
              className: "btn btn-secondary btn-sm",
              style: "margin-top: 10px;",
              text: "Filtreleri Temizle",
              onClick: resetFilters,
            })
          );
        }
        stateEl.append(...emptyChildren);
      }
      return;
    }

    if (stateEl) stateEl.hidden = true;
    if (tableWrapEl) tableWrapEl.hidden = false;
    if (cardsEl) cardsEl.hidden = false;
    if (tbodyEl) tbodyEl.textContent = "";
    if (cardsEl) cardsEl.textContent = "";

    visibleIssues.forEach((issue) => {
      const isSelected = selectedId !== null && Number(selectedId) === Number(issue.id);
      const buildingText = formatBuildingName(issue.building_id, issue.building_name);

      if (tbodyEl) {
        const titleChildren = [
          el("div", { className: "table-issue-title", text: `#${issue.id} · ${issue.title}` }),
        ];
        if (issue.is_synthetic) {
          titleChildren.push(
            el("span", { className: "synthetic-badge", text: "Test Verisi", style: "margin-top: 4px;" })
          );
        }

        const inspectBtn = el(
          "button",
          {
            type: "button",
            className: "btn btn-secondary btn-sm",
            onClick: () => openDetail(issue.id, inspectBtn),
          },
          [createIcon("eye", "icon icon-sm"), el("span", { text: "İncele" })]
        );

        const tr = el(
          "tr",
          {
            "data-issue-id": String(issue.id),
            className: isSelected ? "is-selected-row" : undefined,
          },
          [
            el("td", {}, titleChildren),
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
            el("td", {}, [createStatusBadge(issue.status)]),
            el("td", { text: buildingText }),
            el("td", { text: String(Number(issue.support_count) || 0) }),
            el("td", { text: formatDateTr(issue.created_at) }),
            el("td", {}, [inspectBtn]),
          ]
        );
        tbodyEl.appendChild(tr);
      }

      if (cardsEl) {
        const cardInspectBtn = el(
          "button",
          {
            type: "button",
            className: "btn btn-primary btn-sm",
            onClick: () => openDetail(issue.id, cardInspectBtn),
          },
          [createIcon("eye", "icon icon-sm"), el("span", { text: "İncele / Durum Güncelle" })]
        );

        const badgeItems = [createStatusBadge(issue.status)];
        if (issue.is_synthetic) {
          badgeItems.push(el("span", { className: "synthetic-badge", text: "Test Verisi" }));
        }

        cardsEl.appendChild(
          el(
            "article",
            {
              className: isSelected ? "my-issue-mobile-card is-selected" : "my-issue-mobile-card",
              "data-issue-id": String(issue.id),
            },
            [
              el("div", { className: "issue-card-top" }, [
                el("span", { className: "detail-drawer-id", text: `#${issue.id}` }),
                el("div", { className: "badge-row" }, badgeItems),
              ]),
              el("h3", { className: "my-issue-mobile-title", text: issue.title }),
              el("div", {
                className: "text-xs text-muted",
                text: `${issue.category_name || issue.category_code} · ${buildingText}`,
              }),
              el("div", {
                className: "text-xs text-muted",
                text: `${formatDateTr(issue.created_at)} · ${Number(issue.support_count) || 0} destek`,
              }),
              el("div", { className: "my-issue-mobile-actions" }, [cardInspectBtn]),
            ]
          )
        );
      }
    });
  };

  const validateDateRange = () => {
    if (filterState.date_from && filterState.date_to && filterState.date_from > filterState.date_to) {
      renderAlert(alertEl, "warning", "Başlangıç tarihi bitiş tarihinden büyük olamaz.");
      return false;
    }
    renderAlert(alertEl, "info", "");
    return true;
  };

  const loadIssues = async () => {
    if (!validateDateRange()) {
      return;
    }

    if (loadController) {
      loadController.abort();
    }
    const seq = ++loadSeq;
    const controller = new AbortController();
    loadController = controller;

    syncUrlFromState();
    showLoadingState();
    if (scopeEl) scopeEl.textContent = "Bildirimler yükleniyor...";

    const params = new URLSearchParams({
      limit: String(PAGE_SIZE),
      offset: String(filterState.offset),
      sort: filterState.sort,
      include_synthetic: filterState.include_synthetic ? "true" : "false",
    });
    if (filterState.status) params.set("status", filterState.status);
    if (filterState.category_code) params.set("category_code", filterState.category_code);
    if (filterState.building_id) params.set("building_id", filterState.building_id);
    if (filterState.date_from) params.set("date_from", filterState.date_from);
    if (filterState.date_to) params.set("date_to", filterState.date_to);

    const triggerExport = async (format) => {
    const q = new URLSearchParams({
      format,
      sort: filterState.sort,
      include_synthetic: filterState.include_synthetic ? "true" : "false",
    });
    if (filterState.status) q.set("status", filterState.status);
    if (filterState.category_code) q.set("category_code", filterState.category_code);
    if (filterState.building_id) q.set("building_id", filterState.building_id);
    if (filterState.date_from) q.set("date_from", filterState.date_from);
    if (filterState.date_to) q.set("date_to", filterState.date_to);

    if (exportCsvBtn) exportCsvBtn.disabled = true;
    if (exportGeoJsonBtn) exportGeoJsonBtn.disabled = true;
    renderAlert(alertEl, "info", "");

    try {
      const resp = await fetch(`/api/admin/issues/export?${q.toString()}`, {
        method: "GET",
        credentials: "same-origin",
      });
      if (!resp.ok) {
        let errMsg = "Dışa aktarma işlemi başarısız oldu.";
        try {
          const errJson = await resp.json();
          if (errJson && errJson.error) errMsg = errJson.error;
        } catch {
          // JSON değilse varsayılan hata ile devam et
        }
        throw new Error(errMsg);
      }

      const blob = await resp.blob();
      const scopeTag = filterState.include_synthetic ? "gercek_ve_sentetik" : "yalnizca_gercek";
      const ext = format === "geojson" ? "geojson" : "csv";
      const filename = `kampus360_bildirimler_${scopeTag}.${ext}`;
      const blobUrl = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = blobUrl;
      link.download = filename;
      document.body.appendChild(link);
      link.click();
      link.remove();
      setTimeout(() => URL.revokeObjectURL(blobUrl), 1000);
      closeExportMenu();
      showToast(`${format === "geojson" ? "GeoJSON" : "CSV"} dosyası indirildi.`, "success");
    } catch (err) {
      renderAlert(alertEl, "danger", (err && err.message) || "Dışa aktarma başarısız oldu.");
    } finally {
      if (exportCsvBtn) exportCsvBtn.disabled = false;
      if (exportGeoJsonBtn) exportGeoJsonBtn.disabled = false;
    }
  };

  if (exportCsvBtn) {
    exportCsvBtn.addEventListener("click", () => triggerExport("csv"));
  }
  if (exportGeoJsonBtn) {
    exportGeoJsonBtn.addEventListener("click", () => triggerExport("geojson"));
  }

  try {
      const data = await apiRequest(`/api/admin/issues?${params.toString()}`, {
        signal: controller.signal,
      });
      if (seq !== loadSeq) return;

      const list = Array.isArray(data && data.issues) ? data.issues : [];
      const parsedTotal =
        data && Number.isFinite(Number(data.total_count))
          ? Number(data.total_count)
          : filterState.offset + list.length;

      // Eğer mevcut sayfa durum güncellemesi sonrası boşaldıysa ama kayıt varsa önceki sayfaya dön
      if (list.length === 0 && filterState.offset > 0 && parsedTotal > 0) {
        filterState.offset = Math.max(0, Math.floor((parsedTotal - 1) / PAGE_SIZE) * PAGE_SIZE);
        loadIssues();
        return;
      }

      currentIssues = list;
      totalCount = Math.max(0, parsedTotal);
      renderIssues();
    } catch (err) {
      if (err && err.name === "AbortError") return;
      if (seq !== loadSeq) return;
      currentIssues = [];
      totalCount = 0;
      if (scopeEl) scopeEl.textContent = "Bildirimler alınamadı.";
      if (paginationEl) paginationEl.hidden = true;
      showErrorState((err && err.message) || "Bildirim listesi yüklenirken bir hata oluştu.");
    }
  };

  const resetFilters = () => {
    filterState.status = "";
    filterState.category_code = "";
    filterState.building_id = "";
    filterState.date_from = "";
    filterState.date_to = "";
    filterState.sort = "newest";
    filterState.offset = 0;
    searchQuery = "";
    if (searchInput) searchInput.value = "";
    syncControlsFromState();
    loadIssues();
  };

  detailPanel = createIssueDetailPanel({
    drawerEl,
    getSession: getCachedSession,
    mode: "admin",
    onClose: () => {
      if (drawerBackdropEl) drawerBackdropEl.hidden = true;
      highlightSelection(null);
    },
    onStatusUpdated: () => {
      showToast("Bildirim durumu güncellendi.", "success");
      loadIssues();
    },
  });

  if (drawerBackdropEl) {
    drawerBackdropEl.addEventListener("click", () => detailPanel.close());
  }

  statusTabs.forEach((tab) => {
    tab.addEventListener("click", () => {
      filterState.status = tab.getAttribute("data-status-tab") || "";
      filterState.offset = 0;
      syncControlsFromState();
      loadIssues();
    });
  });

  if (searchInput) {
    searchInput.addEventListener("input", () => {
      searchQuery = searchInput.value;
      renderIssues();
    });
  }

  if (filterToggleBtn && filterPanelEl) {
    filterToggleBtn.addEventListener("click", () => {
      const willOpen = filterPanelEl.hidden;
      filterPanelEl.hidden = !willOpen;
      filterToggleBtn.setAttribute("aria-expanded", String(willOpen));
    });
  }

  const closeExportMenu = () => {
    if (exportMenuEl) exportMenuEl.hidden = true;
    if (exportMenuBtn) exportMenuBtn.setAttribute("aria-expanded", "false");
  };

  if (exportMenuBtn && exportMenuEl) {
    exportMenuBtn.addEventListener("click", (evt) => {
      evt.stopPropagation();
      const willOpen = exportMenuEl.hidden;
      exportMenuEl.hidden = !willOpen;
      exportMenuBtn.setAttribute("aria-expanded", String(willOpen));
    });
    document.addEventListener("click", (evt) => {
      if (exportDropdownEl && !exportDropdownEl.contains(evt.target) && !exportMenuEl.hidden) {
        closeExportMenu();
      }
    });
    document.addEventListener("keydown", (evt) => {
      if (evt.key === "Escape" && !exportMenuEl.hidden) {
        closeExportMenu();
      }
    });
  }

  if (statusSelect) {
    statusSelect.addEventListener("change", () => {
      filterState.status = statusSelect.value;
      filterState.offset = 0;
      syncControlsFromState();
      loadIssues();
    });
  }
  if (categorySelect) {
    categorySelect.addEventListener("change", () => {
      filterState.category_code = categorySelect.value;
      filterState.offset = 0;
      syncControlsFromState();
      loadIssues();
    });
  }
  if (buildingSelect) {
    buildingSelect.addEventListener("change", () => {
      filterState.building_id = buildingSelect.value;
      filterState.offset = 0;
      syncControlsFromState();
      loadIssues();
    });
  }
  if (dateFromInput) {
    dateFromInput.addEventListener("change", () => {
      filterState.date_from = dateFromInput.value;
      filterState.offset = 0;
      syncControlsFromState();
      loadIssues();
    });
  }
  if (dateToInput) {
    dateToInput.addEventListener("change", () => {
      filterState.date_to = dateToInput.value;
      filterState.offset = 0;
      syncControlsFromState();
      loadIssues();
    });
  }
  if (sortSelect) {
    sortSelect.addEventListener("change", () => {
      filterState.sort = VALID_SORTS.has(sortSelect.value) ? sortSelect.value : "newest";
      filterState.offset = 0;
      syncControlsFromState();
      loadIssues();
    });
  }
  if (resetBtn) {
    resetBtn.addEventListener("click", resetFilters);
  }
  if (syntheticToggleBtn) {
    syntheticToggleBtn.addEventListener("click", () => {
      filterState.include_synthetic = !filterState.include_synthetic;
      filterState.offset = 0;
      syncControlsFromState();
      loadIssues();
    });
  }
  if (prevBtn) {
    prevBtn.addEventListener("click", () => {
      if (filterState.offset <= 0) return;
      filterState.offset = Math.max(0, filterState.offset - PAGE_SIZE);
      loadIssues();
    });
  }
  if (nextBtn) {
    nextBtn.addEventListener("click", () => {
      if (filterState.offset + currentIssues.length >= totalCount) return;
      filterState.offset += PAGE_SIZE;
      loadIssues();
    });
  }

  const triggerExport = async (format) => {
    const q = new URLSearchParams({
      format,
      sort: filterState.sort,
      include_synthetic: filterState.include_synthetic ? "true" : "false",
    });
    if (filterState.status) q.set("status", filterState.status);
    if (filterState.category_code) q.set("category_code", filterState.category_code);
    if (filterState.building_id) q.set("building_id", filterState.building_id);
    if (filterState.date_from) q.set("date_from", filterState.date_from);
    if (filterState.date_to) q.set("date_to", filterState.date_to);

    if (exportCsvBtn) exportCsvBtn.disabled = true;
    if (exportGeoJsonBtn) exportGeoJsonBtn.disabled = true;
    renderAlert(alertEl, "info", "");

    try {
      const resp = await fetch(`/api/admin/issues/export?${q.toString()}`, {
        method: "GET",
        credentials: "same-origin",
      });
      if (!resp.ok) {
        let errMsg = "Dışa aktarma işlemi başarısız oldu.";
        try {
          const errJson = await resp.json();
          if (errJson && errJson.error) errMsg = errJson.error;
        } catch {
          // JSON değilse varsayılan hata ile devam et
        }
        throw new Error(errMsg);
      }

      const blob = await resp.blob();
      const scopeTag = filterState.include_synthetic ? "gercek_ve_sentetik" : "yalnizca_gercek";
      const ext = format === "geojson" ? "geojson" : "csv";
      const filename = `kampus360_bildirimler_${scopeTag}.${ext}`;
      const blobUrl = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = blobUrl;
      link.download = filename;
      document.body.appendChild(link);
      link.click();
      link.remove();
      setTimeout(() => URL.revokeObjectURL(blobUrl), 1000);
      closeExportMenu();
      showToast(`${format === "geojson" ? "GeoJSON" : "CSV"} dosyası indirildi.`, "success");
    } catch (err) {
      renderAlert(alertEl, "danger", (err && err.message) || "Dışa aktarma başarısız oldu.");
    } finally {
      if (exportCsvBtn) exportCsvBtn.disabled = false;
      if (exportGeoJsonBtn) exportGeoJsonBtn.disabled = false;
    }
  };

  if (exportCsvBtn) {
    exportCsvBtn.addEventListener("click", () => triggerExport("csv"));
  }
  if (exportGeoJsonBtn) {
    exportGeoJsonBtn.addEventListener("click", () => triggerExport("geojson"));
  }

  try {
    const config = await fetchCampusConfig();
    populateCategoryOptions(categorySelect, config.categories);
    populateBuildingOptions(buildingSelect, config.named_buildings);
  } catch (err) {
    renderAlert(
      alertEl,
      "warning",
      (err && err.message) || "Kategori ve bina filtre seçenekleri yüklenemedi; listeleme devam ediyor."
    );
  }

  syncControlsFromState();
  await loadIssues();
}

initAdminIssuesPage();
