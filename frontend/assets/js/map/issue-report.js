/**
 * Kampüs360 — Sorun Bildirme Form Paneli ve Yarış Koşulu Korumalı Mekânsal Doğrulama
 * Aşama 6.3.2: /api/issues/nearby + POST /api/issues (JSON ve multipart/form-data).
 */

import { ApiError, apiRequest } from "../core/api.js";
import { ROUTES } from "../core/constants.js";
import {
  createIcon,
  createStatusBadge,
  el,
  formatDateTr,
  renderAlert,
  showToast,
} from "../components/ui.js";

const MAX_PHOTO_BYTES = 5 * 1024 * 1024;
const ALLOWED_MIME_TYPES = new Set(["image/jpeg", "image/png", "image/webp"]);
const ALLOWED_EXTENSIONS = new Set([".jpg", ".jpeg", ".png", ".webp"]);

function formatBytesTr(bytes) {
  if (bytes >= 1024 * 1024) {
    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  }
  return `${Math.max(1, Math.round(bytes / 1024))} KB`;
}

function formatBuildingText(nearest) {
  if (!nearest) {
    return "50 m çevrede kayıtlı kampüs binası bulunamadı (açık alan).";
  }
  const dist = Number(nearest.distance_m);
  const distLabel = Number.isFinite(dist) ? `${Math.round(dist)} m` : "";
  const isInside = nearest.match_type === "inside";
  const rawName = typeof nearest.building_name === "string" ? nearest.building_name.trim() : "";

  if (rawName) {
    return isInside
      ? `İlgili bina (içinde): ${rawName}`
      : `En yakın bina: ${rawName} (${distLabel})`;
  }
  return isInside
    ? "İsimsiz bina (kayıtlı OSM adı yok · bina içinde)"
    : `İsimsiz bina (kayıtlı OSM adı yok · ${distLabel})`;
}

function isMobileViewport() {
  return window.matchMedia && window.matchMedia("(max-width: 767px)").matches;
}

export function createIssueReportController({
  listViewEl,
  reportViewEl,
  pickBannerEl,
  pickBannerTextEl,
  pickBannerDoneBtn,
  pickBannerCancelBtn,
  locationPicker,
  categories,
  onMobileViewSwitch,
  onIssueCreated,
  onInspectSimilarIssue,
  onClose,
}) {
  const form = document.getElementById("issue-report-form");
  const closeBtn = document.getElementById("report-close-btn");
  const alertBox = document.getElementById("report-form-alert");
  const discardBox = document.getElementById("report-discard-confirm");
  const discardYesBtn = document.getElementById("report-discard-yes");
  const discardNoBtn = document.getElementById("report-discard-no");

  const coordSummaryEl = document.getElementById("report-coord-summary");
  const pickOnMapBtn = document.getElementById("report-pick-map-btn");
  const spatialBoxEl = document.getElementById("report-spatial-box");
  const similarBoxEl = document.getElementById("report-similar-box");

  const categorySelect = document.getElementById("report-category");
  const categoryChipsEl = document.getElementById("report-category-chips");
  const titleInput = document.getElementById("report-title");
  const descInput = document.getElementById("report-description");
  const photoDropzoneEl = document.getElementById("report-photo-dropzone");
  const photoInput = document.getElementById("report-photo");
  const photoPreviewWrap = document.getElementById("report-photo-preview-wrap");
  const photoPreviewImg = document.getElementById("report-photo-preview-img");
  const photoMetaEl = document.getElementById("report-photo-meta");
  const photoRemoveBtn = document.getElementById("report-photo-remove-btn");

  const locationErrEl = document.getElementById("report-location-error");
  const categoryErrEl = document.getElementById("report-category-error");
  const titleErrEl = document.getElementById("report-title-error");
  const descErrEl = document.getElementById("report-description-error");
  const photoErrEl = document.getElementById("report-photo-error");
  const titleCountEl = document.getElementById("report-title-count");
  const descCountEl = document.getElementById("report-desc-count");

  const submitBtn = document.getElementById("report-submit-btn");
  const cancelBtn = document.getElementById("report-cancel-btn");
  const resultBoxEl = document.getElementById("report-result-box");

  const syncCategoryChips = () => {
    if (!categoryChipsEl) return;
    const current = categorySelect ? categorySelect.value : "";
    categoryChipsEl.querySelectorAll(".category-chip").forEach((chip) => {
      const active = chip.getAttribute("data-category-code") === current;
      chip.classList.toggle("is-selected", active);
      chip.setAttribute("aria-checked", String(active));
    });
  };

  // Kategorileri yalnız /api/campus/config verisinden doldur (sabit liste yok)
  if (categorySelect && Array.isArray(categories)) {
    categorySelect.textContent = "";
    if (categoryChipsEl) categoryChipsEl.textContent = "";
    const placeholder = el("option", { value: "", text: "Kategori seçiniz..." });
    categorySelect.appendChild(placeholder);
    categories.forEach((cat) => {
      categorySelect.appendChild(el("option", { value: cat.code, text: cat.name }));
      if (categoryChipsEl) {
        const chipBtn = el(
          "button",
          {
            type: "button",
            className: "category-chip",
            role: "radio",
            "aria-checked": "false",
            "data-category-code": cat.code,
            onClick: () => {
              categorySelect.value = cat.code;
              categorySelect.dispatchEvent(new Event("change", { bubbles: true }));
              syncCategoryChips();
            },
          },
          [
            el("span", {
              className: "category-chip-dot",
              style: cat.color_hex ? `background-color: ${cat.color_hex};` : undefined,
              "aria-hidden": "true",
            }),
            el("span", { text: cat.name }),
          ]
        );
        categoryChipsEl.appendChild(chipBtn);
      }
    });
  }

  let isOpen = false;
  let isSubmitting = false;
  let selectedCoords = null; // { lon, lat }
  let selectedPhoto = null;
  let previewObjectUrl = null;
  let spatialState = "idle"; // idle | checking | valid | outside | error
  let lastSpatialData = null;
  let nearbySeq = 0;
  let nearbyAbortController = null;

  const setFieldError = (inputEl, errorEl, message) => {
    if (inputEl) {
      if (message) {
        inputEl.setAttribute("aria-invalid", "true");
      } else {
        inputEl.removeAttribute("aria-invalid");
      }
    }
    if (errorEl) {
      errorEl.textContent = message || "";
      errorEl.hidden = !message;
    }
  };

  const clearPhotoPreviewUrl = () => {
    if (previewObjectUrl) {
      URL.revokeObjectURL(previewObjectUrl);
      previewObjectUrl = null;
    }
  };

  const clearPhotoSelection = () => {
    selectedPhoto = null;
    clearPhotoPreviewUrl();
    if (photoInput) photoInput.value = "";
    if (photoPreviewImg) photoPreviewImg.removeAttribute("src");
    if (photoPreviewWrap) photoPreviewWrap.hidden = true;
    if (photoMetaEl) photoMetaEl.textContent = "";
    setFieldError(photoInput, photoErrEl, "");
  };

  const isDirty = () => {
    if (!isOpen || !form || form.hidden) return false;
    return Boolean(
      selectedCoords ||
        selectedPhoto ||
        (categorySelect && categorySelect.value) ||
        (titleInput && titleInput.value.trim()) ||
        (descInput && descInput.value.trim())
    );
  };

  const updateCharCounts = () => {
    if (titleCountEl && titleInput) {
      titleCountEl.textContent = `${titleInput.value.trim().length} / 160`;
    }
    if (descCountEl && descInput) {
      descCountEl.textContent = `${descInput.value.trim().length} / 2000`;
    }
  };

  const updateSubmitState = () => {
    if (!submitBtn) return;
    const blockedBySpatial =
      !selectedCoords ||
      spatialState === "checking" ||
      spatialState === "outside" ||
      spatialState === "error";
    submitBtn.disabled = isSubmitting || blockedBySpatial;
  };

  const renderSpatialBox = () => {
    if (!spatialBoxEl) return;
    spatialBoxEl.textContent = "";

    if (!selectedCoords) {
      spatialBoxEl.appendChild(
        el("div", { className: "spatial-card spatial-card--muted" }, [
          createIcon("map-pin", "icon icon-sm"),
          el("span", {
            text: "Harita üzerinde sorunun bulunduğu noktaya tıklayın. Kampüs sınırı ve en yakın bina otomatik doğrulanır.",
          }),
        ])
      );
      return;
    }

    if (spatialState === "checking") {
      spatialBoxEl.appendChild(
        el("div", { className: "spatial-card spatial-card--info", role: "status" }, [
          createIcon("crosshair", "icon icon-sm"),
          el("span", {
            text: "Kampüs sınırı, en yakın bina ve 30 m benzer bildirimler doğrulanıyor...",
          }),
        ])
      );
      return;
    }

    if (spatialState === "outside") {
      spatialBoxEl.appendChild(
        el("div", { className: "spatial-card spatial-card--danger", role: "alert" }, [
          createIcon("circle-x", "icon icon-sm"),
          el("div", { className: "spatial-card-body" }, [
            el("strong", { text: "Konum kampüs sınırları dışında" }),
            el("span", {
              text: "Yalnızca SAÜ Esentepe Kampüsü içerisindeki noktalar için bildirim oluşturulabilir. Lütfen haritadan kampüs içinde yeni bir konum seçin.",
            }),
          ]),
        ])
      );
      return;
    }

    if (spatialState === "error") {
      const retryBtn = el("button", {
        type: "button",
        className: "btn btn-secondary btn-sm",
        text: "Doğrulamayı Tekrar Dene",
        onClick: () => runSpatialValidation(),
      });
      spatialBoxEl.appendChild(
        el("div", { className: "spatial-card spatial-card--danger", role: "alert" }, [
          createIcon("circle-x", "icon icon-sm"),
          el("div", { className: "spatial-card-body" }, [
            el("strong", { text: "Mekânsal doğrulama tamamlanamadı" }),
            el("span", {
              text: "Sunucu yanıtı alınamadı. Doğrulama tamamlanmadan bildirim gönderilemez.",
            }),
            retryBtn,
          ]),
        ])
      );
      return;
    }

    if (spatialState === "valid" && lastSpatialData) {
      const buildingText = formatBuildingText(lastSpatialData.nearest_building);
      spatialBoxEl.appendChild(
        el("div", { className: "spatial-card spatial-card--success", role: "status" }, [
          createIcon("circle-check", "icon icon-sm"),
          el("div", { className: "spatial-card-body" }, [
            el("strong", { text: "Kampüs sınırı doğrulandı" }),
            el("span", { text: buildingText }),
          ]),
        ])
      );
    }
  };

  const renderSimilarIssues = () => {
    if (!similarBoxEl) return;
    similarBoxEl.textContent = "";

    if (spatialState !== "valid" || !lastSpatialData) {
      similarBoxEl.hidden = true;
      return;
    }

    const selectedCategory = categorySelect ? categorySelect.value : "";
    if (!selectedCategory) {
      similarBoxEl.hidden = false;
      similarBoxEl.appendChild(
        el("div", { className: "similar-hint" }, [
          createIcon("info", "icon icon-sm"),
          el("span", {
            text: "30 m çevredeki benzer açık bildirimleri kontrol etmek için kategori seçiniz.",
          }),
        ])
      );
      return;
    }

    const items = Array.isArray(lastSpatialData.nearby_similar_issues)
      ? lastSpatialData.nearby_similar_issues
      : [];

    if (items.length === 0) {
      similarBoxEl.hidden = false;
      similarBoxEl.appendChild(
        el("div", { className: "similar-hint similar-hint--clear" }, [
          createIcon("circle-check", "icon icon-sm"),
          el("span", {
            text: "30 m çevrede aynı kategoride açık benzer bildirim bulunmadı.",
          }),
        ])
      );
      return;
    }

    similarBoxEl.hidden = false;
    const listEl = el("div", { className: "similar-list" });
    items.forEach((item) => {
      const distText = `${Number(item.distance_m).toFixed(1)} m`;
      const supportCountEl = el("span", {
        "data-similar-support-count": String(item.issue_id),
        text: `${Number(item.support_count) || 0} destek`,
      });
      const inspectBtn = el(
        "button",
        {
          type: "button",
          className: "btn btn-secondary btn-sm similar-inspect-btn",
          "data-support-issue-id": String(item.issue_id),
          onClick: () => {
            if (typeof onInspectSimilarIssue === "function") {
              onInspectSimilarIssue(item.issue_id, inspectBtn);
            }
          },
        },
        [createIcon("thumbs-up", "icon icon-sm"), el("span", { text: "İncele ve Destekle" })]
      );

      listEl.appendChild(
        el("article", { className: "similar-item" }, [
          el("div", { className: "similar-item-top" }, [
            el("strong", { className: "similar-item-title", text: item.title }),
            createStatusBadge(item.status),
          ]),
          el("div", { className: "similar-item-meta" }, [
            el("span", { text: `Mesafe: ${distText}` }),
            el("span", { text: "·" }),
            supportCountEl,
          ]),
          inspectBtn,
        ])
      );
    });

    const card = el("div", { className: "similar-warning-card", role: "region", "aria-label": "Yakın benzer bildirim uyarısı" }, [
      el("div", { className: "similar-warning-head" }, [
        createIcon("info", "icon icon-sm"),
        el("strong", {
          text: `30 m çevrede aynı kategoride ${items.length} benzer açık bildirim bulundu`,
        }),
      ]),
      el("p", {
        className: "similar-warning-desc",
        text: "Aynı sorunu tekrar bildirmek yerine mevcut kaydı inceleyebilirsiniz; farklı bir sorunsa yeni bildirime devam edebilirsiniz.",
      }),
      listEl,
    ]);
    similarBoxEl.appendChild(card);
  };

  const updateCoordSummary = () => {
    if (!coordSummaryEl) return;
    if (!selectedCoords) {
      coordSummaryEl.textContent = "Henüz konum seçilmedi";
      coordSummaryEl.classList.remove("has-coords");
      if (pickOnMapBtn) {
        pickOnMapBtn.textContent = "Haritadan Konum Seç";
      }
      return;
    }
    coordSummaryEl.textContent = `${selectedCoords.lat.toFixed(6)}, ${selectedCoords.lon.toFixed(6)} (EPSG:4326)`;
    coordSummaryEl.classList.add("has-coords");
    if (pickOnMapBtn) {
      pickOnMapBtn.textContent = "Konumu Haritada Değiştir";
    }
  };

  const runSpatialValidation = async () => {
    if (!selectedCoords) {
      spatialState = "idle";
      lastSpatialData = null;
      renderSpatialBox();
      renderSimilarIssues();
      updateSubmitState();
      return;
    }

    if (nearbyAbortController) {
      nearbyAbortController.abort();
    }
    const seq = ++nearbySeq;
    const controller = new AbortController();
    nearbyAbortController = controller;

    spatialState = "checking";
    lastSpatialData = null;
    locationPicker.setValidity("pending");
    renderSpatialBox();
    renderSimilarIssues();
    updateSubmitState();

    const params = new URLSearchParams({
      lon: String(selectedCoords.lon),
      lat: String(selectedCoords.lat),
      radius_m: "30",
    });
    const catCode = categorySelect ? categorySelect.value.trim() : "";
    if (catCode) {
      params.set("category_code", catCode);
    }

    try {
      const data = await apiRequest(`/api/issues/nearby?${params.toString()}`, {
        signal: controller.signal,
      });
      // Yarış koşulu koruması: daha yeni bir konum/kategori isteği başlatıldıysa bu yanıtı yoksay
      if (seq !== nearbySeq) return;

      lastSpatialData = data;
      if (data && data.in_campus) {
        spatialState = "valid";
        locationPicker.setValidity("valid");
        setFieldError(null, locationErrEl, "");
      } else {
        spatialState = "outside";
        locationPicker.setValidity("invalid");
      }
      renderSpatialBox();
      renderSimilarIssues();
      updateSubmitState();
    } catch (err) {
      if (err && err.name === "AbortError") return;
      if (seq !== nearbySeq) return;

      spatialState = "error";
      lastSpatialData = null;
      locationPicker.setValidity("pending");
      renderSpatialBox();
      renderSimilarIssues();
      updateSubmitState();
    }
  };

  const setPickBannerVisible = (visible) => {
    if (!pickBannerEl) return;
    pickBannerEl.hidden = !visible;
    if (pickBannerTextEl) {
      pickBannerTextEl.textContent = selectedCoords
        ? "Konum seçildi. Değiştirmek için haritada başka bir noktaya tıklayabilirsiniz."
        : "Sorun konumunu seçmek için harita üzerinde bir noktaya tıklayın.";
    }
    if (pickBannerDoneBtn) {
      pickBannerDoneBtn.hidden = !isMobileViewport() || !selectedCoords;
    }
  };

  const resetFormFields = () => {
    if (nearbyAbortController) {
      nearbyAbortController.abort();
      nearbyAbortController = null;
    }
    nearbySeq += 1;
    selectedCoords = null;
    spatialState = "idle";
    lastSpatialData = null;
    locationPicker.clearSelection();

    if (form) {
      form.reset();
      form.hidden = false;
    }
    syncCategoryChips();
    if (resultBoxEl) {
      resultBoxEl.hidden = true;
      resultBoxEl.textContent = "";
    }
    if (discardBox) discardBox.hidden = true;
    clearPhotoSelection();
    renderAlert(alertBox, "info", "");
    setFieldError(null, locationErrEl, "");
    setFieldError(categorySelect, categoryErrEl, "");
    setFieldError(titleInput, titleErrEl, "");
    setFieldError(descInput, descErrEl, "");
    updateCoordSummary();
    updateCharCounts();
    renderSpatialBox();
    renderSimilarIssues();
    updateSubmitState();
  };

  const closeImmediately = () => {
    isOpen = false;
    locationPicker.stopPicking();
    resetFormFields();
    setPickBannerVisible(false);
    if (reportViewEl) reportViewEl.hidden = true;
    if (listViewEl) listViewEl.hidden = false;
    if (typeof onClose === "function") onClose();
  };

  const requestClose = () => {
    if (!isOpen) return;
    if (isDirty() && discardBox) {
      discardBox.hidden = false;
      if (discardNoBtn) discardNoBtn.focus();
      return;
    }
    closeImmediately();
  };

  const start = () => {
    isOpen = true;
    resetFormFields();
    if (listViewEl) listViewEl.hidden = true;
    if (reportViewEl) reportViewEl.hidden = false;
    locationPicker.startPicking();
    setPickBannerVisible(true);

    if (isMobileViewport() && typeof onMobileViewSwitch === "function") {
      onMobileViewSwitch("map");
    } else if (categorySelect) {
      categorySelect.focus();
    }
  };

  const handleLocationPicked = ({ lon, lat }) => {
    if (!isOpen) return;
    selectedCoords = { lon, lat };
    if (discardBox) discardBox.hidden = true;
    updateCoordSummary();
    setPickBannerVisible(true);
    runSpatialValidation();

    // Mobilde konum seçildikten sonra formu aç ki kullanıcı alanları doldurabilsin
    if (isMobileViewport() && typeof onMobileViewSwitch === "function") {
      onMobileViewSwitch("list");
    }
  };

  const renderCreatedResult = (data) => {
    if (!resultBoxEl || !data || !data.issue) return;
    const issue = data.issue;
    const buildingInfo = data.building_match
      ? formatBuildingText(data.building_match)
      : issue.building && issue.building.name
        ? `İlgili bina: ${issue.building.name}`
        : "50 m çevrede kayıtlı kampüs binası bulunamadı (açık alan).";

    const locText =
      issue.location &&
      typeof issue.location.lat === "number" &&
      typeof issue.location.lon === "number"
        ? `${issue.location.lat.toFixed(6)}, ${issue.location.lon.toFixed(6)}`
        : "—";

    resultBoxEl.textContent = "";
    resultBoxEl.hidden = false;

    const summaryCard = el("div", { className: "report-result-card", role: "status" }, [
      el("div", { className: "alert alert-success" }, [
        createIcon("circle-check", "icon icon-sm"),
        el("span", { text: data.message || "Sorun bildirimi başarıyla oluşturuldu." }),
      ]),
      el("div", { className: "report-result-header" }, [
        el("span", { className: "report-result-id", text: `Bildirim #${issue.id}` }),
        createStatusBadge(issue.status),
      ]),
      el("h3", { className: "report-result-title", text: issue.title }),
      el("dl", { className: "report-result-dl" }, [
        el("div", { className: "report-result-row" }, [
          el("dt", { text: "Kategori" }),
          el("dd", { text: (issue.category && issue.category.name) || "—" }),
        ]),
        el("div", { className: "report-result-row" }, [
          el("dt", { text: "Bina / Konum" }),
          el("dd", { text: buildingInfo }),
        ]),
        el("div", { className: "report-result-row" }, [
          el("dt", { text: "Koordinat" }),
          el("dd", { text: locText }),
        ]),
        el("div", { className: "report-result-row" }, [
          el("dt", { text: "Fotoğraf" }),
          el("dd", {
            text: issue.has_photo ? "Yüklendi (EXIF metaverileri temizlendi)" : "Eklenmedi",
          }),
        ]),
        el("div", { className: "report-result-row" }, [
          el("dt", { text: "Oluşturulma" }),
          el("dd", { text: formatDateTr(issue.created_at) }),
        ]),
      ]),
      el("div", { className: "report-result-actions" }, [
        el("button", {
          type: "button",
          className: "btn btn-primary btn-sm",
          text: "Yeni Sorun Bildir",
          onClick: () => start(),
        }),
        el("button", {
          type: "button",
          className: "btn btn-secondary btn-sm",
          text: "Panele Dön",
          onClick: () => closeImmediately(),
        }),
      ]),
    ]);

    resultBoxEl.appendChild(summaryCard);
  };

  // Olay dinleyicileri
  if (closeBtn) closeBtn.addEventListener("click", requestClose);
  if (cancelBtn) cancelBtn.addEventListener("click", requestClose);
  if (pickBannerCancelBtn) pickBannerCancelBtn.addEventListener("click", requestClose);

  if (pickBannerDoneBtn) {
    pickBannerDoneBtn.addEventListener("click", () => {
      if (typeof onMobileViewSwitch === "function") {
        onMobileViewSwitch("list");
      }
    });
  }

  if (discardYesBtn) {
    discardYesBtn.addEventListener("click", () => closeImmediately());
  }
  if (discardNoBtn) {
    discardNoBtn.addEventListener("click", () => {
      if (discardBox) discardBox.hidden = true;
    });
  }

  if (pickOnMapBtn) {
    pickOnMapBtn.addEventListener("click", () => {
      locationPicker.startPicking();
      setPickBannerVisible(true);
      if (isMobileViewport() && typeof onMobileViewSwitch === "function") {
        onMobileViewSwitch("map");
      }
    });
  }

  if (categorySelect) {
    categorySelect.addEventListener("change", () => {
      syncCategoryChips();
      setFieldError(categorySelect, categoryErrEl, "");
      if (selectedCoords) {
        runSpatialValidation();
      } else {
        renderSimilarIssues();
      }
    });
  }

  if (titleInput) {
    titleInput.addEventListener("input", () => {
      setFieldError(titleInput, titleErrEl, "");
      updateCharCounts();
    });
  }

  if (descInput) {
    descInput.addEventListener("input", () => {
      setFieldError(descInput, descErrEl, "");
      updateCharCounts();
    });
  }

  const applyPhotoFile = (file) => {
    setFieldError(photoInput, photoErrEl, "");
    if (!file) {
      clearPhotoSelection();
      return;
    }

    const dotIdx = file.name.lastIndexOf(".");
    const ext = dotIdx >= 0 ? file.name.slice(dotIdx).toLowerCase() : "";
    const mimeOk = file.type ? ALLOWED_MIME_TYPES.has(file.type) : true;
    const extOk = ext ? ALLOWED_EXTENSIONS.has(ext) : ALLOWED_MIME_TYPES.has(file.type);

    if (!mimeOk || !extOk) {
      clearPhotoSelection();
      setFieldError(
        photoInput,
        photoErrEl,
        "Yalnızca JPEG, PNG veya WEBP biçiminde fotoğraf yüklenebilir."
      );
      return;
    }

    if (file.size === 0) {
      clearPhotoSelection();
      setFieldError(photoInput, photoErrEl, "Seçilen fotoğraf dosyası boş.");
      return;
    }

    if (file.size > MAX_PHOTO_BYTES) {
      clearPhotoSelection();
      setFieldError(
        photoInput,
        photoErrEl,
        "Fotoğraf boyutu en fazla 5 MB olabilir."
      );
      return;
    }

    clearPhotoPreviewUrl();
    selectedPhoto = file;
    previewObjectUrl = URL.createObjectURL(file);
    if (photoPreviewImg) {
      photoPreviewImg.src = previewObjectUrl;
      photoPreviewImg.alt = `Yüklenecek fotoğraf önizlemesi: ${file.name}`;
    }
    if (photoMetaEl) {
      photoMetaEl.textContent = `${file.name} (${formatBytesTr(file.size)})`;
    }
    if (photoPreviewWrap) photoPreviewWrap.hidden = false;
  };

  if (photoInput) {
    photoInput.addEventListener("change", () => {
      applyPhotoFile(photoInput.files && photoInput.files[0]);
    });
  }

  if (photoDropzoneEl) {
    photoDropzoneEl.addEventListener("dragover", (evt) => {
      evt.preventDefault();
      photoDropzoneEl.classList.add("is-dragover");
    });
    photoDropzoneEl.addEventListener("dragleave", () => {
      photoDropzoneEl.classList.remove("is-dragover");
    });
    photoDropzoneEl.addEventListener("drop", (evt) => {
      evt.preventDefault();
      photoDropzoneEl.classList.remove("is-dragover");
      const file = evt.dataTransfer && evt.dataTransfer.files && evt.dataTransfer.files[0];
      if (file) {
        applyPhotoFile(file);
      }
    });
  }

  if (photoRemoveBtn) {
    photoRemoveBtn.addEventListener("click", () => clearPhotoSelection());
  }

  window.addEventListener("beforeunload", (evt) => {
    if (isDirty()) {
      evt.preventDefault();
      evt.returnValue = "";
    }
  });

  if (form) {
    form.addEventListener("submit", async (evt) => {
      evt.preventDefault();
      if (isSubmitting) return;

      renderAlert(alertBox, "info", "");
      if (discardBox) discardBox.hidden = true;

      const categoryCode = categorySelect ? categorySelect.value.trim() : "";
      const title = titleInput ? titleInput.value.trim() : "";
      const description = descInput ? descInput.value.trim() : "";

      let firstInvalid = null;

      if (!selectedCoords) {
        setFieldError(null, locationErrEl, "Lütfen harita üzerinden bir konum seçin.");
        firstInvalid = firstInvalid || pickOnMapBtn;
      } else if (spatialState === "checking") {
        setFieldError(null, locationErrEl, "Mekânsal doğrulama tamamlanana kadar bekleyin.");
        firstInvalid = firstInvalid || pickOnMapBtn;
      } else if (spatialState === "outside") {
        setFieldError(
          null,
          locationErrEl,
          "Seçilen konum kampüs dışındadır. Lütfen kampüs içinde yeni bir nokta seçin."
        );
        firstInvalid = firstInvalid || pickOnMapBtn;
      } else if (spatialState !== "valid") {
        setFieldError(null, locationErrEl, "Konum doğrulanamadı. Lütfen doğrulamayı tekrar deneyin.");
        firstInvalid = firstInvalid || pickOnMapBtn;
      } else {
        setFieldError(null, locationErrEl, "");
      }

      if (!categoryCode) {
        setFieldError(categorySelect, categoryErrEl, "Lütfen bir sorun kategorisi seçin.");
        firstInvalid = firstInvalid || categorySelect;
      } else {
        setFieldError(categorySelect, categoryErrEl, "");
      }

      if (title.length < 5 || title.length > 160) {
        setFieldError(
          titleInput,
          titleErrEl,
          "Başlık en az 5, en fazla 160 karakter olmalıdır."
        );
        firstInvalid = firstInvalid || titleInput;
      } else {
        setFieldError(titleInput, titleErrEl, "");
      }

      if (description.length < 10 || description.length > 2000) {
        setFieldError(
          descInput,
          descErrEl,
          "Açıklama en az 10, en fazla 2000 karakter olmalıdır."
        );
        firstInvalid = firstInvalid || descInput;
      } else {
        setFieldError(descInput, descErrEl, "");
      }

      if (firstInvalid) {
        firstInvalid.focus();
        return;
      }

      isSubmitting = true;
      const defaultBtnText = submitBtn ? submitBtn.textContent : "Bildirimi Gönder";
      if (submitBtn) {
        submitBtn.disabled = true;
        submitBtn.setAttribute("aria-busy", "true");
        submitBtn.textContent = "Bildirim gönderiliyor...";
      }

      let requestBody;
      if (selectedPhoto) {
        const fd = new FormData();
        fd.append("category_code", categoryCode);
        fd.append("title", title);
        fd.append("description", description);
        fd.append("lon", String(selectedCoords.lon));
        fd.append("lat", String(selectedCoords.lat));
        fd.append("photo", selectedPhoto);
        requestBody = fd;
      } else {
        requestBody = {
          category_code: categoryCode,
          title,
          description,
          lon: selectedCoords.lon,
          lat: selectedCoords.lat,
        };
      }

      try {
        const data = await apiRequest("/api/issues", {
          method: "POST",
          body: requestBody,
        });

        isSubmitting = false;
        if (submitBtn) {
          submitBtn.removeAttribute("aria-busy");
          submitBtn.textContent = defaultBtnText;
        }

        locationPicker.stopPicking();
        locationPicker.clearSelection();
        setPickBannerVisible(false);
        clearPhotoSelection();
        selectedCoords = null;
        spatialState = "idle";

        if (form) {
          form.reset();
          form.hidden = true;
        }

        if (data && data.issue) {
          locationPicker.focusCreatedLocation(data.issue);
          renderCreatedResult(data);
          showToast(`#${data.issue.id} numaralı bildiriminiz oluşturuldu.`, "success");
          if (typeof onIssueCreated === "function") {
            onIssueCreated(data.issue);
          }
        }
      } catch (err) {
        isSubmitting = false;
        if (submitBtn) {
          submitBtn.removeAttribute("aria-busy");
          submitBtn.textContent = defaultBtnText;
        }
        updateSubmitState();

        // Başarısız kayıtta form içeriği korunur
        if (err instanceof ApiError) {
          if (err.status === 401) {
            renderAlert(
              alertBox,
              "danger",
              "Oturumunuz sona erdi. Bildirim göndermek için lütfen tekrar giriş yapın."
            );
            if (alertBox) {
              alertBox.appendChild(
                el("a", {
                  className: "btn btn-secondary btn-sm",
                  href: `${ROUTES.login}?durum=oturum_bitti&next=${encodeURIComponent(ROUTES.map)}`,
                  text: "Giriş Sayfasına Git",
                  style: "margin-top: 8px;",
                })
              );
            }
          } else if (err.status === 403) {
            renderAlert(
              alertBox,
              "danger",
              "Güvenlik doğrulaması başarısız (CSRF). Sayfayı yenileyip tekrar deneyin."
            );
          } else if (err.status === 413) {
            setFieldError(photoInput, photoErrEl, "Fotoğraf boyutu 5 MB sınırını aşıyor.");
            renderAlert(alertBox, "danger", "Fotoğraf boyutu izin verilen 5 MB sınırını aşıyor.");
          } else if (err.status === 422) {
            spatialState = "outside";
            locationPicker.setValidity("invalid");
            renderSpatialBox();
            updateSubmitState();
            renderAlert(
              alertBox,
              "danger",
              err.message || "Seçilen konum SAÜ Esentepe Kampüsü sınırları dışındadır."
            );
          } else if (err.status === 0) {
            renderAlert(
              alertBox,
              "danger",
              "Sunucuya bağlanılamadı. Ağ bağlantınızı kontrol edip tekrar deneyin."
            );
          } else {
            renderAlert(alertBox, "danger", err.message || "Bildirim oluşturulamadı.");
          }
        } else {
          renderAlert(alertBox, "danger", "Bildirim gönderilirken beklenmeyen bir hata oluştu.");
        }
      }
    });
  }

  const syncSimilarSupportCount = (issueId, supportCount) => {
    if (!similarBoxEl) return;
    const node = similarBoxEl.querySelector(
      `[data-similar-support-count="${Number(issueId)}"]`
    );
    if (node) {
      node.textContent = `${Number(supportCount) || 0} destek`;
    }
  };

  return {
    start,
    requestClose,
    isOpen: () => isOpen,
    handleLocationPicked,
    syncSimilarSupportCount,
  };
}
