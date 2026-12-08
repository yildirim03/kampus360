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
import { fetchCampusConfig } from "../map/campus-config.js";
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

const STATUS_ORDER = ["open", "in_review", "planned", "resolved", "rejected"];
const MAX_ADMIN_NOTE_LENGTH = 1000;

export function createIssueDetailPanel({
  drawerEl,
  getSession,
  mode = "map", // "map" | "my-issues" | "admin"
  onClose,
  onFocusIssue,
  onSupportChanged,
  onStatusUpdated,
  onIssueUpdated,
  onIssueDeleted,
}) {
  if (!drawerEl) {
    throw new Error("Bildirim detay paneli hedefi bulunamadı.");
  }

  let currentIssueId = null;
  let currentIssue = null;
  let detailSeq = 0;
  let detailController = null;
  let supportBusy = false;
  let statusBusy = false;
  let ownerBusy = false;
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
    retryBtn.focus();
  };

  const renderIssue = (issue, { statusSuccessMessage = "", ownerSuccessMessage = "" } = {}) => {
    currentIssue = issue;
    drawerEl.textContent = "";
    drawerEl.hidden = false;

    const session = typeof getSession === "function" ? getSession() : null;
    const isAuth = Boolean(session && session.authenticated);
    const isAdminMode = mode === "admin";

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

    const headMetaItems = [
      el("span", { className: "detail-drawer-id", text: `Bildirim #${issue.id}` }),
      createStatusBadge(issue.status),
    ];
    if (issue.is_synthetic) {
      headMetaItems.push(el("span", { className: "synthetic-badge", text: "Test Verisi" }));
    }

    const header = el("div", { className: "detail-drawer-header" }, [
      el("div", { className: "detail-drawer-head-meta" }, headMetaItems),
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

    // Destekleme / harita aksiyon çubuğu
    const supportFeedbackEl = el("div", {
      className: "detail-support-feedback",
      "aria-live": "polite",
    });

    const actionRow = el("div", { className: "detail-action-row" });

    if (isAdminMode) {
      if (typeof onFocusIssue === "function") {
        actionRow.appendChild(
          el(
            "button",
            {
              type: "button",
              className: "btn btn-secondary btn-sm",
              onClick: () => onFocusIssue(issue),
            },
            [createIcon("crosshair", "icon icon-sm"), el("span", { text: "Haritada Odaklan" })]
          )
        );
      }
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
    } else {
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

    // Bildirim sahibi işlemleri (yalnızca öğrenci modunda ve kendi bildiriminde)
    if (!isAdminMode && isAuth && issue.is_owner) {
      const ownerSection = el(
        "section",
        { className: "detail-section detail-owner-section", "aria-label": "Bildirim yönetimi" },
        [el("h3", { className: "detail-section-title", text: "Bildirim İşlemleri" })]
      );

      if (issue.status !== "open") {
        ownerSection.appendChild(
          el("p", {
            className: "detail-owner-lock-note",
            text: "Bu bildirim yönetici işlemine alındığı için artık düzenlenemez veya silinemez.",
          })
        );
      } else {
        const ownerFeedbackEl = el("div", {
          id: "owner-action-feedback",
          className: "detail-owner-feedback",
          "aria-live": "polite",
        });
        if (ownerSuccessMessage) {
          renderAlert(ownerFeedbackEl, "success", ownerSuccessMessage);
        }

        const editBtn = el(
          "button",
          {
            type: "button",
            id: "detail-owner-edit-btn",
            className: "btn btn-secondary btn-sm",
          },
          [el("span", { text: "Düzenle" })]
        );
        const deleteBtn = el(
          "button",
          {
            type: "button",
            id: "detail-owner-delete-btn",
            className: "btn btn-danger btn-sm",
          },
          [el("span", { text: "Sil" })]
        );
        const ownerActionRow = el("div", { className: "detail-owner-actions" }, [
          editBtn,
          deleteBtn,
        ]);

        // Satır içi silme onay kutusu
        const deleteConfirmYesBtn = el("button", {
          type: "button",
          id: "owner-delete-confirm-yes",
          className: "btn btn-danger btn-sm",
          text: "Evet, Kalıcı Olarak Sil",
        });
        const deleteConfirmNoBtn = el("button", {
          type: "button",
          id: "owner-delete-confirm-no",
          className: "btn btn-secondary btn-sm",
          text: "Vazgeç",
        });
        const deleteConfirmBox = el(
          "div",
          {
            id: "owner-delete-confirm",
            className: "detail-owner-confirm",
            role: "alertdialog",
            "aria-label": "Bildirimi silme onayı",
            hidden: "hidden",
          },
          [
            el("p", {
              className: "detail-owner-confirm-text",
              text: "Bu bildirim (varsa fotoğrafı ve destekleri dahil) kalıcı olarak silinecek. Emin misiniz?",
            }),
            el("div", { className: "detail-owner-confirm-actions" }, [
              deleteConfirmYesBtn,
              deleteConfirmNoBtn,
            ]),
          ]
        );
        deleteConfirmBox.hidden = true;

        // Satır içi düzenleme formu
        const titleInput = el("input", {
          type: "text",
          id: "owner-edit-title",
          className: "form-control",
          name: "title",
          minlength: "5",
          maxlength: "160",
          value: issue.title || "",
        });
        titleInput.value = issue.title || "";

        const catCode = (issue.category && issue.category.code) || "";
        const catName = (issue.category && issue.category.name) || catCode || "Kategori";
        const catSelect = el("select", {
          id: "owner-edit-category",
          className: "form-select",
          name: "category_code",
        }, [el("option", { value: catCode, text: catName })]);
        catSelect.value = catCode;

        const descInput = el("textarea", {
          id: "owner-edit-description",
          className: "form-textarea",
          name: "description",
          rows: "4",
          minlength: "10",
          maxlength: "2000",
        });
        descInput.value = issue.description || "";

        const saveBtn = el("button", {
          type: "submit",
          id: "owner-edit-save-btn",
          className: "btn btn-primary btn-sm",
          text: "Kaydet",
        });
        const cancelEditBtn = el("button", {
          type: "button",
          id: "owner-edit-cancel-btn",
          className: "btn btn-secondary btn-sm",
          text: "Vazgeç",
        });

        const editForm = el(
          "form",
          {
            id: "owner-edit-form",
            className: "owner-edit-form",
            novalidate: "novalidate",
            hidden: "hidden",
          },
          [
            el("div", { className: "form-group" }, [
              el("label", { className: "form-label", for: "owner-edit-title", text: "Başlık" }),
              titleInput,
            ]),
            el("div", { className: "form-group" }, [
              el("label", { className: "form-label", for: "owner-edit-category", text: "Kategori" }),
              catSelect,
            ]),
            el("div", { className: "form-group" }, [
              el("label", { className: "form-label", for: "owner-edit-description", text: "Açıklama" }),
              descInput,
            ]),
            el("div", { className: "detail-owner-confirm-actions" }, [saveBtn, cancelEditBtn]),
          ]
        );
        editForm.hidden = true;

        editBtn.addEventListener("click", async () => {
          deleteConfirmBox.hidden = true;
          editForm.hidden = !editForm.hidden;
          renderAlert(ownerFeedbackEl, "info", "");
          if (!editForm.hidden) {
            try {
              const cfg = await fetchCampusConfig();
              if (cfg && Array.isArray(cfg.categories) && cfg.categories.length > 0) {
                catSelect.textContent = "";
                cfg.categories.forEach((cat) => {
                  const opt = el("option", { value: cat.code, text: cat.name });
                  if (cat.code === catCode) opt.selected = true;
                  catSelect.appendChild(opt);
                });
              }
            } catch {
              // Mevcut kategori seçeneği korunur
            }
            titleInput.focus();
          }
        });

        cancelEditBtn.addEventListener("click", () => {
          editForm.hidden = true;
          titleInput.value = issue.title || "";
          descInput.value = issue.description || "";
          renderAlert(ownerFeedbackEl, "info", "");
          editBtn.focus();
        });

        editForm.addEventListener("submit", async (evt) => {
          evt.preventDefault();
          if (ownerBusy) return;

          const nextTitle = titleInput.value.trim();
          const nextDesc = descInput.value.trim();
          const nextCat = catSelect.value;

          if (nextTitle.length < 5 || nextTitle.length > 160) {
            renderAlert(ownerFeedbackEl, "danger", "Başlık 5 ile 160 karakter arasında olmalıdır.");
            titleInput.focus();
            return;
          }
          if (nextDesc.length < 10 || nextDesc.length > 2000) {
            renderAlert(
              ownerFeedbackEl,
              "danger",
              "Açıklama 10 ile 2000 karakter arasında olmalıdır."
            );
            descInput.focus();
            return;
          }

          ownerBusy = true;
          saveBtn.disabled = true;
          saveBtn.setAttribute("aria-busy", "true");
          renderAlert(ownerFeedbackEl, "info", "");

          try {
            const res = await apiRequest(`/api/issues/${currentIssue.id}`, {
              method: "PATCH",
              body: {
                title: nextTitle,
                description: nextDesc,
                category_code: nextCat,
              },
            });
            ownerBusy = false;
            const updatedIssue = (res && res.issue) || currentIssue;
            renderIssue(updatedIssue, {
              ownerSuccessMessage: (res && res.message) || "Bildiriminiz güncellendi.",
            });
            if (typeof onIssueUpdated === "function") {
              onIssueUpdated({ issue: updatedIssue });
            }
          } catch (err) {
            ownerBusy = false;
            saveBtn.disabled = false;
            saveBtn.removeAttribute("aria-busy");
            renderAlert(
              ownerFeedbackEl,
              "danger",
              (err && err.message) || "Bildirim güncellenirken bir hata oluştu."
            );
          }
        });

        deleteBtn.addEventListener("click", () => {
          editForm.hidden = true;
          deleteConfirmBox.hidden = !deleteConfirmBox.hidden;
          renderAlert(ownerFeedbackEl, "info", "");
          if (!deleteConfirmBox.hidden) {
            deleteConfirmNoBtn.focus();
          }
        });

        deleteConfirmNoBtn.addEventListener("click", () => {
          deleteConfirmBox.hidden = true;
          deleteBtn.focus();
        });

        deleteConfirmYesBtn.addEventListener("click", async () => {
          if (ownerBusy) return;
          ownerBusy = true;
          deleteConfirmYesBtn.disabled = true;
          deleteConfirmYesBtn.setAttribute("aria-busy", "true");
          renderAlert(ownerFeedbackEl, "info", "");

          const targetId = currentIssue.id;
          try {
            const res = await apiRequest(`/api/issues/${targetId}`, { method: "DELETE" });
            ownerBusy = false;
            close();
            if (typeof onIssueDeleted === "function") {
              onIssueDeleted({ issueId: targetId, result: res });
            }
          } catch (err) {
            ownerBusy = false;
            deleteConfirmYesBtn.disabled = false;
            deleteConfirmYesBtn.removeAttribute("aria-busy");
            renderAlert(
              ownerFeedbackEl,
              "danger",
              (err && err.message) || "Bildirim silinirken bir hata oluştu."
            );
          }
        });

        ownerSection.append(ownerActionRow, ownerFeedbackEl, editForm, deleteConfirmBox);
      }

      body.appendChild(ownerSection);
    }

    // Yönetici durum güncelleme formu (yalnızca mode === "admin")
    if (isAdminMode) {
      const statusFeedbackEl = el("div", {
        className: "admin-status-feedback",
        "aria-live": "polite",
      });
      if (statusSuccessMessage) {
        renderAlert(statusFeedbackEl, "success", statusSuccessMessage);
      }

      const statusSelect = el(
        "select",
        {
          id: "admin-status-select",
          className: "form-select",
          name: "status",
        },
        STATUS_ORDER.map((code) => {
          const opt = el("option", { value: code, text: statusLabel(code) });
          if (code === issue.status) opt.selected = true;
          return opt;
        })
      );

      const noteInput = el("textarea", {
        id: "admin-status-note",
        className: "form-textarea admin-status-note",
        name: "note",
        rows: "3",
        maxlength: String(MAX_ADMIN_NOTE_LENGTH),
        placeholder: "İsteğe bağlı yönetici değerlendirme veya müdahale notu (en fazla 1000 karakter)...",
      });

      const noteCounter = el("span", {
        className: "form-help",
        text: `0 / ${MAX_ADMIN_NOTE_LENGTH} karakter`,
      });

      const previewLine = el("p", {
        className: "admin-status-preview",
        text: "",
      });

      const submitBtn = el(
        "button",
        {
          type: "submit",
          id: "admin-status-submit",
          className: "btn btn-primary btn-sm btn-block",
        },
        [createIcon("circle-check", "icon icon-sm"), el("span", { text: "Durumu Güncelle" })]
      );

      const updatePreview = () => {
        const nextStatus = statusSelect.value;
        const noteText = noteInput.value.trim();
        noteCounter.textContent = `${noteInput.value.length} / ${MAX_ADMIN_NOTE_LENGTH} karakter`;

        if (nextStatus === issue.status && !noteText) {
          previewLine.textContent =
            "Kaydetmek için yeni bir durum seçin veya açıklayıcı not girin.";
          submitBtn.disabled = true;
        } else if (nextStatus === issue.status) {
          previewLine.textContent = `Mevcut durum (${statusLabel(issue.status)}) korunarak durum geçmişine not eklenecek.`;
          submitBtn.disabled = statusBusy;
        } else {
          previewLine.textContent = `Geçiş: ${statusLabel(issue.status)} → ${statusLabel(nextStatus)}${noteText ? " (not ekli)" : ""}`;
          submitBtn.disabled = statusBusy;
        }
      };

      statusSelect.addEventListener("change", updatePreview);
      noteInput.addEventListener("input", updatePreview);
      updatePreview();

      const statusForm = el(
        "form",
        {
          id: "admin-status-form",
          className: "admin-status-form",
          novalidate: "novalidate",
        },
        [
          el("div", { className: "form-group" }, [
            el("label", { className: "form-label", for: "admin-status-select", text: "Yeni Durum" }),
            statusSelect,
          ]),
          el("div", { className: "form-group" }, [
            el("label", { className: "form-label", for: "admin-status-note", text: "Yönetici Notu" }),
            noteInput,
            noteCounter,
          ]),
          previewLine,
          statusFeedbackEl,
          submitBtn,
        ]
      );

      statusForm.addEventListener("submit", async (evt) => {
        evt.preventDefault();
        if (statusBusy) return;

        const nextStatus = statusSelect.value;
        const noteText = noteInput.value.trim();

        if (!STATUS_ORDER.includes(nextStatus)) {
          renderAlert(statusFeedbackEl, "danger", "Geçerli bir bildirim durumu seçin.");
          return;
        }
        if (noteText.length > MAX_ADMIN_NOTE_LENGTH) {
          renderAlert(
            statusFeedbackEl,
            "danger",
            `Yönetici notu en fazla ${MAX_ADMIN_NOTE_LENGTH} karakter olabilir.`
          );
          return;
        }
        if (nextStatus === currentIssue.status && !noteText) {
          renderAlert(
            statusFeedbackEl,
            "warning",
            "Mevcut durum zaten seçili. Durumu değiştirin veya bir not ekleyin."
          );
          return;
        }

        statusBusy = true;
        submitBtn.disabled = true;
        submitBtn.setAttribute("aria-busy", "true");
        renderAlert(statusFeedbackEl, "info", "");

        try {
          const result = await apiRequest(`/api/admin/issues/${currentIssue.id}/status`, {
            method: "PATCH",
            body: { status: nextStatus, note: noteText },
          });

          const refreshedData = await apiRequest(`/api/issues/${currentIssue.id}`);
          const refreshedIssue = (refreshedData && refreshedData.issue) || {
            ...currentIssue,
            status: nextStatus,
            updated_at: result.updated_at || currentIssue.updated_at,
          };

          statusBusy = false;
          renderIssue(refreshedIssue, {
            statusSuccessMessage: `Bildirim durumu "${statusLabel(nextStatus)}" olarak güncellendi.`,
          });

          if (typeof onStatusUpdated === "function") {
            onStatusUpdated({
              issueId: refreshedIssue.id,
              result,
              issue: refreshedIssue,
            });
          }
        } catch (err) {
          statusBusy = false;
          submitBtn.removeAttribute("aria-busy");
          updatePreview();

          if (err instanceof ApiError && (err.status === 401 || err.status === 403)) {
            renderAlert(
              statusFeedbackEl,
              "danger",
              (err && err.message) || "Yönetici oturumu veya CSRF doğrulaması başarısız oldu."
            );
          } else {
            renderAlert(
              statusFeedbackEl,
              "danger",
              (err && err.message) || "Durum güncellenirken bir hata oluştu."
            );
          }
        }
      });

      const statusSection = el(
        "section",
        { className: "detail-section", "aria-label": "Bildirim durumunu güncelle" },
        [
          el("h3", { className: "detail-section-title", text: "Durum Güncelle" }),
          statusForm,
        ]
      );
      body.appendChild(statusSection);
    }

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
    } else if (!lastTriggerEl && document.activeElement instanceof HTMLElement) {
      lastTriggerEl = document.activeElement;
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
