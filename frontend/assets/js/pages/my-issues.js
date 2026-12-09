/**
 * Kampüs360 — Bildirimlerim Sayfası (/bildirimlerim)
 * Aşama 6.3.3: Yalnızca oturum açmış kullanıcının kendi bildirimleri (/api/issues/mine),
 * durum filtresi, detay & kronolojik durum geçmişi, izinli fotoğraf ve haritada göster bağlantısı.
 */

import { initShell } from "./shell.js";
import { ApiError, apiRequest } from "../core/api.js";
import { buildLoginRedirectUrl, getCachedSession } from "../core/auth.js";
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

function formatBuildingText(building) {
  if (!building) return "Kampüs açık alanı";
  const name = typeof building.name === "string" ? building.name.trim() : "";
  return name || "İsimsiz bina";
}

async function initMyIssuesPage() {
  const session = await initShell();
  if (!session || !session.authenticated) return;

  const statusTabs = document.querySelectorAll("[data-my-status-tab]");
  const sumTotalEl = document.getElementById("my-sum-total");
  const sumActiveEl = document.getElementById("my-sum-active");
  const sumResolvedEl = document.getElementById("my-sum-resolved");
  const statusSelect = document.getElementById("my-issues-status");
  const countEl = document.getElementById("my-issues-count");
  const resetFilterBtn = document.getElementById("my-issues-reset-filter");
  const alertBox = document.getElementById("my-issues-alert");
  const loadingEl = document.getElementById("my-issues-loading");
  const emptyEl = document.getElementById("my-issues-empty");
  const tableWrapEl = document.getElementById("my-issues-table-wrap");
  const tbodyEl = document.getElementById("my-issues-tbody");
  const cardsEl = document.getElementById("my-issues-cards");
  const detailDrawerEl = document.getElementById("my-issue-detail-drawer");
  const drawerBackdropEl = document.getElementById("my-issues-drawer-backdrop");

  let allMyIssues = [];
  let selectedId = null;

  const detailPanel = createIssueDetailPanel({
    drawerEl: detailDrawerEl,
    getSession: getCachedSession,
    mode: "my-issues",
    onClose: () => {
      if (drawerBackdropEl) drawerBackdropEl.hidden = true;
      selectedId = null;
      syncSelectedHighlight();
    },
    onSupportChanged: ({ issueId, supported_by_me, support_count }) => {
      const target = allMyIssues.find((it) => Number(it.id) === Number(issueId));
      if (target) {
        target.supported_by_me = supported_by_me;
        target.support_count = support_count;
      }
      renderList();
    },
    onIssueUpdated: ({ issue }) => {
      if (!issue) return;
      const idx = allMyIssues.findIndex((it) => Number(it.id) === Number(issue.id));
      if (idx !== -1) {
        allMyIssues[idx] = { ...allMyIssues[idx], ...issue };
      }
      renderList();
      showToast(`#${issue.id} numaralı bildiriminiz güncellendi.`, "success");
    },
    onIssueDeleted: ({ issueId }) => {
      allMyIssues = allMyIssues.filter((it) => Number(it.id) !== Number(issueId));
      selectedId = null;
      renderList();
      showToast(`#${issueId} numaralı bildiriminiz kalıcı olarak silindi.`, "success");
    },
  });

  if (drawerBackdropEl) {
    drawerBackdropEl.addEventListener("click", () => detailPanel.close());
  }

  const syncSelectedHighlight = () => {
    const idStr = selectedId === null ? "" : String(selectedId);
    if (tbodyEl) {
      tbodyEl.querySelectorAll("tr[data-issue-id]").forEach((tr) => {
        tr.classList.toggle("is-selected-row", tr.getAttribute("data-issue-id") === idStr);
      });
    }
    if (cardsEl) {
      cardsEl.querySelectorAll("[data-issue-id]").forEach((card) => {
        card.classList.toggle("is-selected", card.getAttribute("data-issue-id") === idStr);
      });
    }
  };

  const openDetail = (issueId, triggerEl) => {
    selectedId = Number(issueId);
    syncSelectedHighlight();
    if (drawerBackdropEl) drawerBackdropEl.hidden = false;
    detailPanel.open(selectedId, { triggerEl });
  };

  const syncSummaryStrip = () => {
    const total = allMyIssues.length;
    let active = 0;
    let resolved = 0;
    allMyIssues.forEach((it) => {
      if (it.status === "resolved") resolved += 1;
      else if (["open", "in_review", "planned"].includes(it.status)) active += 1;
    });
    if (sumTotalEl) sumTotalEl.textContent = String(total);
    if (sumActiveEl) sumActiveEl.textContent = String(active);
    if (sumResolvedEl) sumResolvedEl.textContent = String(resolved);
  };

  const syncStatusTabs = () => {
    const cur = statusSelect ? statusSelect.value : "";
    statusTabs.forEach((tab) => {
      const val = tab.getAttribute("data-my-status-tab") || "";
      const active = val === cur;
      tab.classList.toggle("is-active", active);
      tab.setAttribute("aria-selected", String(active));
    });
  };

  const renderList = () => {
    syncSummaryStrip();
    syncStatusTabs();
    const statusFilter = statusSelect ? statusSelect.value : "";
    const filtered = statusFilter
      ? allMyIssues.filter((it) => it.status === statusFilter)
      : allMyIssues;

    if (resetFilterBtn) {
      resetFilterBtn.hidden = !statusFilter;
    }

    if (countEl) {
      if (allMyIssues.length === 0) {
        countEl.textContent = "Toplam: 0 bildirim";
      } else if (statusFilter) {
        countEl.textContent = `Gösterilen: ${filtered.length} / Toplam: ${allMyIssues.length} bildirim`;
      } else {
        countEl.textContent = `Toplam: ${allMyIssues.length} bildirim`;
      }
    }

    if (tbodyEl) tbodyEl.textContent = "";
    if (cardsEl) cardsEl.textContent = "";
    if (emptyEl) {
      emptyEl.textContent = "";
      emptyEl.hidden = true;
    }

    if (filtered.length === 0) {
      if (tableWrapEl) tableWrapEl.hidden = true;
      if (cardsEl) cardsEl.hidden = true;
      if (emptyEl) {
        emptyEl.hidden = false;
        const isFilteredEmpty = allMyIssues.length > 0 && Boolean(statusFilter);
        const actionEl = isFilteredEmpty
          ? el("button", {
              type: "button",
              className: "btn btn-secondary btn-sm",
              style: "margin-top: 12px;",
              text: "Filtreyi Temizle",
              onClick: () => {
                if (statusSelect) statusSelect.value = "";
                renderList();
              },
            })
          : el(
              "a",
              {
                className: "btn btn-primary btn-sm",
                href: `${ROUTES.map}?bildir=1`,
                style: "margin-top: 12px;",
              },
              [createIcon("plus", "icon icon-sm"), el("span", { text: "İlk Sorunu Bildir" })]
            );

        emptyEl.appendChild(
          el("div", { className: "empty-state" }, [
            createIcon("clipboard-list", "icon"),
            el("p", {
              className: "empty-state-title",
              text: isFilteredEmpty
                ? "Bu duruma ait bildiriminiz bulunmuyor"
                : "Henüz oluşturduğunuz bir bildirim yok",
            }),
            el("p", {
              className: "text-sm",
              style: "margin: 0;",
              text: isFilteredEmpty
                ? "Diğer bildirimlerinizi görmek için durum filtresini temizleyebilirsiniz."
                : "Kampüs haritasından konum seçerek yeni bir sorun bildirimi oluşturabilirsiniz.",
            }),
            actionEl,
          ])
        );
      }
      return;
    }

    if (tableWrapEl) tableWrapEl.hidden = false;
    if (cardsEl) cardsEl.hidden = false;

    filtered.forEach((issue) => {
      const mapHref = `${ROUTES.map}?bildirim=${encodeURIComponent(String(issue.id))}`;
      const buildingLabel = formatBuildingText(issue.building);
      const dateLabel = formatDateTr(issue.created_at);
      const supportText = String(Number(issue.support_count) || 0);

      // Masaüstü tablo satırı
      if (tbodyEl) {
        const detailBtn = el("button", {
          type: "button",
          className: "btn btn-secondary btn-sm",
          text: "Detay",
          onClick: () => openDetail(issue.id, detailBtn),
        });
        const mapLink = el(
          "a",
          { className: "btn btn-ghost btn-sm", href: mapHref },
          [createIcon("map", "icon icon-sm"), el("span", { text: "Haritada Göster" })]
        );

        const tr = el(
          "tr",
          {
            "data-issue-id": String(issue.id),
            className: selectedId === Number(issue.id) ? "is-selected-row" : undefined,
          },
          [
            el("td", {}, [
              el("div", { className: "table-issue-title", text: issue.title }),
              el("span", { className: "text-xs text-muted", text: `#${issue.id}` }),
            ]),
            el("td", { text: (issue.category && issue.category.name) || "—" }),
            el("td", {}, [createStatusBadge(issue.status)]),
            el("td", { text: buildingLabel }),
            el("td", { text: supportText }),
            el("td", { className: "text-xs text-muted", text: dateLabel }),
            el("td", {}, [el("div", { className: "table-actions" }, [detailBtn, mapLink])]),
          ]
        );
        tbodyEl.appendChild(tr);
      }

      // Mobil kart görünümü
      if (cardsEl) {
        const mobileDetailBtn = el("button", {
          type: "button",
          className: "btn btn-secondary btn-sm",
          text: "Detayları Gör",
          onClick: () => openDetail(issue.id, mobileDetailBtn),
        });
        const mobileMapLink = el(
          "a",
          { className: "btn btn-ghost btn-sm", href: mapHref },
          [createIcon("map", "icon icon-sm"), el("span", { text: "Haritada Göster" })]
        );

        cardsEl.appendChild(
          el(
            "article",
            {
              className:
                selectedId === Number(issue.id)
                  ? "my-issue-mobile-card is-selected"
                  : "my-issue-mobile-card",
              "data-issue-id": String(issue.id),
            },
            [
              el("div", { className: "issue-card-top" }, [
                el("span", {
                  className: "text-xs text-muted",
                  text: `#${issue.id} · ${(issue.category && issue.category.name) || ""}`,
                }),
                createStatusBadge(issue.status),
              ]),
              el("h2", { className: "my-issue-mobile-title", text: issue.title }),
              el("div", { className: "issue-card-meta" }, [
                el("span", { className: "issue-card-meta-item" }, [
                  createIcon("building", "icon icon-sm"),
                  el("span", { text: buildingLabel }),
                ]),
              ]),
              el("div", { className: "issue-card-footer" }, [
                el("span", { className: "issue-card-date", text: dateLabel }),
                el("span", { className: "issue-card-support" }, [
                  createIcon("thumbs-up", "icon icon-sm"),
                  el("span", { text: supportText }),
                ]),
              ]),
              el("div", { className: "my-issue-mobile-actions" }, [mobileDetailBtn, mobileMapLink]),
            ]
          )
        );
      }
    });
  };

  const loadMyIssues = async () => {
    renderAlert(alertBox, "info", "");
    if (loadingEl) loadingEl.hidden = true;
    if (emptyEl) emptyEl.hidden = true;
    if (cardsEl) cardsEl.hidden = true;
    if (tableWrapEl && tbodyEl) {
      tableWrapEl.hidden = false;
      tbodyEl.textContent = "";
      tbodyEl.append(...createSkeletonRows(4, 7));
    }

    try {
      const data = await apiRequest("/api/issues/mine");
      if (loadingEl) loadingEl.hidden = true;
      allMyIssues = Array.isArray(data && data.issues) ? data.issues : [];
      renderList();
    } catch (err) {
      if (loadingEl) loadingEl.hidden = true;
      if (err instanceof ApiError && err.status === 401) {
        window.location.replace(buildLoginRedirectUrl("oturum_bitti"));
        return;
      }
      if (countEl) countEl.textContent = "Veri alınamadı";
      renderAlert(
        alertBox,
        "danger",
        (err && err.message) || "Bildirimleriniz yüklenirken bir sunucu hatası oluştu."
      );
      if (alertBox) {
        alertBox.appendChild(
          el("button", {
            type: "button",
            className: "btn btn-secondary btn-sm",
            style: "margin-top: 8px;",
            text: "Tekrar Dene",
            onClick: loadMyIssues,
          })
        );
      }
    }
  };

  statusTabs.forEach((tab) => {
    tab.addEventListener("click", () => {
      if (statusSelect) {
        statusSelect.value = tab.getAttribute("data-my-status-tab") || "";
      }
      renderList();
    });
  });

  if (statusSelect) {
    statusSelect.addEventListener("change", renderList);
  }
  if (resetFilterBtn) {
    resetFilterBtn.addEventListener("click", () => {
      if (statusSelect) statusSelect.value = "";
      renderList();
    });
  }

  await loadMyIssues();
}

initMyIssuesPage();
