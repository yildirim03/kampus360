/**
 * Kampüs360 — Ortak Bildirim Detay Paneli, Durum Geçmişi ve Destekleme Bileşeni
 * Hem /harita hem /bildirimlerim sayfalarında yeniden kullanılır.
 *
 * Güvenlik ve Gizlilik:
 *   - Yalnızca API'nin izin verdiği `photo_url` kullanılır; yetkisiz/oturumsuz
 *     durumda fotoğraf isteği atılmaz.
 *   - Tüm kullanıcı metinleri `textContent` ile işlenir; kontrolsüz innerHTML yoktur.
 *   - Destekleme / geri alma CSRF korumalı `apiRequest` ile yapılır; hata hâlinde
 *     destek sayısı yanlış değiştirilmez.
 */

import { ApiError, apiRequest } from "../core/api.js";
import { ISSUE_STATUSES, ROUTES } from "../core/constants.js";
import { createIcon, createStatusBadge, el, formatDateTr, renderAlert } from "./ui.js";

function formatBuildingLabel(building) {
  if (!building) {
    return "50 m çevrede kayıtlı kampüs binası bulunamadı";
  }
  const name = typeof building.name === "string" ? building.name.trim() : "";
  return name || "İsimsiz bina (kayıtlı OSM adı yok)";
}

function formatRoleLabel(role) {
  if (role === "admin") return "Yönetici";
  return "Bildirim Sahibi";
}

function statusLabel(code) {
  return (ISSUE_STATUSES[code] && ISSUE_STATUSES[code].label) || String(code || "Bilinmiyor");
}

export function createIssueDetailPanel({
  drawerEl,
  getSession,
  mode = "map", // "map" | "my-issues"
  onClose,
  onFocusIssue,
  onSupportChanged,
}) {
  if (!drawerEl) {
    throw new Error("Bildirim detay paneli hedefi bulunamadı.");
  }

  let currentIssueId = null;
  let currentIssue = null;
  let detailSeq = 0;
  let detailController = null;
  let supportBusy = false;
  let lastTriggerEl = null;

  const close = () => {
    if (detailController) {
      detailController.abort();
      detailController = null;
    }
    currentIssueId = null;
    currentIssue = null;
    drawerEl.hidden = true;
    drawerEl.textContent = "";
    if (typeof onClose === "function") {
      onClose();
    }
    if (lastTriggerEl && typeof lastTriggerEl.focus === "function" && document.contains(lastTriggerEl)) {
      lastTriggerEl.focus();
      lastTriggerEl = null;
    }
  };

  document.addEventListener("keydown", (evt) => {
    if (evt.key === "Escape" && !drawerEl.hidden) {
      close();
    }
  });

  const renderLoading = (issueId) => {
    drawerEl.textContent = "";
    drawerEl.hidden = false;

    const closeBtn = el(
      "button",
      {
        type: "button",
        className: "layer-panel-close",
        "aria-label": "Bildirim detayını kapat",
        onClick: close,
      },
      [createIcon("x", "icon icon-sm")]
    );

    drawerEl.append(
      el("div", { className: "detail-drawer-header" }, [
        el("span", { className: "detail-drawer-id", text: `Bildirim #${issueId}` }),
        closeBtn,
      ]),
      el("div", { className: "detail-drawer-body" }, [
        el("div", { className: "detail-loading", role: "status" }, [
          createIcon("refresh-cw", "icon icon-sm"),
          el("span", { text: "Bildirim ayrıntıları yükleniyor..." }),
        ]),
      ])
    );
  };

  const renderError = (issueId, message) => {
    drawerEl.textContent = "";
    drawerEl.hidden = false;

    const closeBtn = el(
      "button",
      {
        type: "button",
        className: "layer-panel-close",
        "aria-label": "Bildirim detayını kapat",
        onClick: close,
      },
      [createIcon("x", "icon icon-sm")]
    );

    const retryBtn = el("button", {
      type: "button",
      className: "btn btn-secondary btn-sm",
      text: "Tekrar Dene",
      onClick: () => open(issueId),
    });

    drawerEl.append(
      el("div", { className: "detail-drawer-header" }, [
        el("span", { className: "detail-drawer-id", text: `Bildirim #${issueId}` }),
        closeBtn,
      ]),
      el("div", { className: "detail-drawer-body" }, [
        el("div", { className: "alert alert-danger", role: "alert" }, [
          createIcon("circle-x", "icon icon-sm"),
          el("span", { text: message }),
        ]),
        retryBtn,
      ])
    );
  };

  const renderIssue = (issue) => {
    currentIssue = issue;
    drawerEl.textContent = "";
    drawerEl.hidden = false;

    const session = typeof getSession === "function" ? getSession() : null;
    const isAuth = Boolean(session && session.authenticated);

    const closeBtn = el(
      "button",
      {
        type: "button",
        className: "layer-panel-close",
        "aria-label": "Bildirim detayını kapat",
        onClick: close,
      },
      [createIcon("x", "icon icon-sm")]
    );

    const header = el("div", { className: "detail-drawer-header" }, [
      el("div", { className: "detail-drawer-head-meta" }, [
        el("span", { className: "detail-drawer-id", text: `Bildirim #${issue.id}` }),
        createStatusBadge(issue.status),
      ]),
      closeBtn,
    ]);

    const body = el("div", { className: "detail-drawer-body" });

    // Başlık ve kategori
    body.append(
      el("div", { className: "detail-category-chip" }, [
        el("span", {
          className: "detail-category-dot",
          style: issue.category && issue.category.color_hex
            ? `background-color: ${issue.category.color_hex};`
            : undefined,
          "aria-hidden": "true",
        }),
        el("span", { text: (issue.category && issue.category.name) || "Kategori belirtilmedi" }),
      ]),
      el("h2", { className: "detail-title", text: issue.title }),
      el("p", { className: "detail-description", text: issue.description })
    );

    // Destekleme ve haritada odaklanma aksiyon çubuğu
    const supportFeedbackEl = el("div", {
      className: "detail-support-feedback",
      "aria-live": "polite",
    });

    const actionRow = el("div", { className: "detail-action-row" });

    const isRejected = issue.status === "rejected";
    if (isRejected) {
      actionRow.appendChild(
        el("span", { className: "detail-support-locked" }, [
          createIcon("circle-x", "icon icon-sm"),
          el("span", { text: "Reddedilmiş bildirimler desteklenemez" }),
        ])
      );
    } else {
      const supportCountLabel = `${Number(issue.support_count) || 0} destek`;
      const supportBtn = el(
        "button",
        {
          type: "button",
          id: "detail-support-btn",
          className: issue.supported_by_me ? "btn btn-primary btn-sm" : "btn btn-secondary btn-sm",
          "aria-pressed": String(Boolean(issue.supported_by_me)),
        },
        [
          createIcon("thumbs-up", "icon icon-sm"),
          el("span", {
            text: !isAuth
              ? `Destekle (${supportCountLabel})`
              : issue.supported_by_me
                ? `Destekledin · Geri Al (${supportCountLabel})`
                : `Destekle (${supportCountLabel})`,
          }),
        ]
      );

      supportBtn.addEventListener("click", async () => {
        if (supportBusy) return;
        if (!isAuth) {
          const returnPath = mode === "my-issues" ? ROUTES.myIssues : ROUTES.map;
          window.location.assign(`${ROUTES.login}?next=${encodeURIComponent(returnPath)}`);
          return;
        }

        supportBusy = true;
        supportBtn.disabled = true;
        supportBtn.setAttribute("aria-busy", "true");
        renderAlert(supportFeedbackEl, "info", "");

        const method = currentIssue.supported_by_me ? "DELETE" : "POST";
        try {
          const res = await apiRequest(`/api/issues/${currentIssue.id}/support`, { method });
          supportBusy = false;
          currentIssue.supported_by_me = Boolean(res.supported_by_me);
          currentIssue.support_count = Number(res.support_count);

          if (typeof onSupportChanged === "function") {
            onSupportChanged({
              issueId: currentIssue.id,
              supported_by_me: currentIssue.supported_by_me,
              support_count: currentIssue.support_count,
            });
          }
          renderIssue(currentIssue);
        } catch (err) {
          supportBusy = false;
          supportBtn.disabled = false;
          supportBtn.removeAttribute("aria-busy");

          if (err instanceof ApiError && err.status === 401) {
            renderAlert(
              supportFeedbackEl,
              "danger",
              "Oturumunuz sona erdi. Desteklemek için yeniden giriş yapın."
            );
          } else {
            renderAlert(
              supportFeedbackEl,
              "danger",
              (err && err.message) || "Destek işlemi tamamlanamadı."
            );
          }
        }
      });

      actionRow.appendChild(supportBtn);
    }

    if (mode === "my-issues") {
      actionRow.appendChild(
        el(
          "a",
          {
            className: "btn btn-secondary btn-sm",
            href: `${ROUTES.map}?bildirim=${encodeURIComponent(String(issue.id))}`,
          },
          [createIcon("map", "icon icon-sm"), el("span", { text: "Haritada Göster" })]
        )
      );
    } else if (typeof onFocusIssue === "function") {
      actionRow.appendChild(
        el(
          "button",
          {
            type: "button",
            className: "btn btn-secondary btn-sm",
            onClick: () => onFocusIssue(issue),
          },
          [createIcon("crosshair", "icon icon-sm"), el("span", { text: "Konuma Odaklan" })]
        )
      );
    }

    body.append(actionRow, supportFeedbackEl);

    // Meta bilgiler (Bina, konum, tarih, destek)
    const locText =
      issue.location &&
      typeof issue.location.lat === "number" &&
      typeof issue.location.lon === "number"
        ? `${issue.location.lat.toFixed(6)}, ${issue.location.lon.toFixed(6)}`
        : "—";

    const metaList = el("dl", { className: "detail-meta-dl" }, [
      el("div", { className: "detail-meta-row" }, [
        el("dt", { text: "Bina / Konum" }),
        el("dd", { text: formatBuildingLabel(issue.building) }),
      ]),
      el("div", { className: "detail-meta-row" }, [
        el("dt", { text: "Koordinat" }),
        el("dd", { text: locText }),
      ]),
      el("div", { className: "detail-meta-row" }, [
        el("dt", { text: "Oluşturulma" }),
        el("dd", { text: formatDateTr(issue.created_at) }),
      ]),
      el("div", { className: "detail-meta-row" }, [
        el("dt", { text: "Son Güncelleme" }),
        el("dd", { text: formatDateTr(issue.updated_at) }),
      ]),
      el("div", { className: "detail-meta-row" }, [
        el("dt", { text: "Destek Sayısı" }),
        el("dd", { text: String(Number(issue.support_count) || 0) }),
      ]),
    ]);
    body.appendChild(metaList);

    // İzinli fotoğraf bölümü
    const photoSection = el("section", { className: "detail-section", "aria-label": "Bildirim fotoğrafı" }, [
      el("h3", { className: "detail-section-title", text: "Fotoğraf" }),
    ]);

    if (issue.photo_url) {
      const imgWrap = el("div", { className: "detail-photo-wrap" });
      const img = el("img", {
        className: "detail-photo-img",
        src: issue.photo_url,
        alt: `Bildirim #${issue.id} fotoğrafı: ${issue.title}`,
        loading: "lazy",
      });
      img.addEventListener("error", () => {
        imgWrap.textContent = "";
        imgWrap.appendChild(
          el("div", { className: "detail-photo-placeholder" }, [
            createIcon("image", "icon icon-sm"),
            el("span", { text: "Fotoğraf yüklenemedi veya erişim izni sona erdi." }),
          ])
        );
      });
      imgWrap.appendChild(img);
      photoSection.appendChild(imgWrap);
    } else if (issue.has_photo) {
      const notice = el("div", { className: "detail-photo-placeholder" }, [
        createIcon("shield", "icon icon-sm"),
        el("span", {
          text: isAuth
            ? "Bu kaydın fotoğrafını görüntüleme yetkiniz bulunmuyor."
            : "Bu bildirimde fotoğraf mevcuttur. Fotoğrafı görüntülemek için giriş yapmanız gerekiyor.",
        }),
      ]);
      photoSection.appendChild(notice);
      if (!isAuth) {
        photoSection.appendChild(
          el("a", {
            className: "btn btn-secondary btn-sm",
            href: `${ROUTES.login}?next=${encodeURIComponent(ROUTES.map)}`,
            text: "Giriş Yap",
            style: "margin-top: 8px;",
          })
        );
      }
    } else {
      photoSection.appendChild(
        el("div", { className: "detail-photo-placeholder" }, [
          createIcon("image", "icon icon-sm"),
          el("span", { text: "Bu bildirim için fotoğraf eklenmemiş." }),
        ])
      );
    }
    body.appendChild(photoSection);

    // Kronolojik durum geçmişi zaman çizelgesi
    const historySection = el(
      "section",
      { className: "detail-section", "aria-label": "Durum geçmişi" },
      [el("h3", { className: "detail-section-title", text: "Durum Geçmişi" })]
    );

    const history = Array.isArray(issue.status_history) ? issue.status_history : [];
    if (history.length === 0) {
      historySection.appendChild(
        el("p", { className: "text-xs text-muted", text: "Durum geçmişi kaydı bulunmuyor." })
      );
    } else {
      const timeline = el("ol", { className: "status-timeline" });
      history.forEach((step) => {
        const transitionText = step.old_status
          ? `${statusLabel(step.old_status)} → ${statusLabel(step.new_status)}`
          : statusLabel(step.new_status);

        const itemChildren = [
          el("div", { className: "timeline-head" }, [
            createStatusBadge(step.new_status),
            el("span", { className: "timeline-date", text: formatDateTr(step.changed_at) }),
          ]),
          el("div", { className: "timeline-meta" }, [
            el("span", { text: transitionText }),
            el("span", { text: "·" }),
            el("span", { text: formatRoleLabel(step.changed_by_role) }),
          ]),
        ];
        if (step.note) {
          itemChildren.push(el("p", { className: "timeline-note", text: step.note }));
        }
        timeline.appendChild(el("li", { className: "timeline-item" }, itemChildren));
      });
      historySection.appendChild(timeline);
    }
    body.appendChild(historySection);

    drawerEl.append(header, body);
    closeBtn.focus();
  };

  const open = async (issueId, { triggerEl = null } = {}) => {
    const id = Number(issueId);
    if (!Number.isInteger(id) || id <= 0) return;

    if (triggerEl) {
      lastTriggerEl = triggerEl;
    }

    if (detailController) {
      detailController.abort();
    }
    const seq = ++detailSeq;
    const controller = new AbortController();
    detailController = controller;
    currentIssueId = id;

    renderLoading(id);

    try {
      const data = await apiRequest(`/api/issues/${id}`, { signal: controller.signal });
      if (seq !== detailSeq) return;
      if (!data || !data.issue) {
        renderError(id, "Bildirim bilgisi alınamadı.");
        return;
      }
      renderIssue(data.issue);
    } catch (err) {
      if (err && err.name === "AbortError") return;
      if (seq !== detailSeq) return;
      renderError(id, (err && err.message) || "Bildirim ayrıntıları yüklenirken bir hata oluştu.");
    }
  };

  return {
    open,
    close,
    isOpen: () => !drawerEl.hidden,
    getCurrentIssueId: () => currentIssueId,
  };
}
