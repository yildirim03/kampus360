/**
 * Kampüs360 — Giriş Sayfası Akışı (/giris)
 * /api/auth/login entegrasyonu, Türkçe doğrulama, yükleniyor durumu ve
 * open-redirect korumalı rol bazlı yönlendirme.
 */

import { ApiError } from "../core/api.js";
import { loginUser, resolveSafeNextUrl } from "../core/auth.js";
import { renderAlert } from "../components/ui.js";
import { initShell } from "./shell.js";

const EMAIL_RE = /^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$/;

function setFieldError(inputEl, errorEl, message) {
  if (!inputEl || !errorEl) return;
  if (message) {
    inputEl.setAttribute("aria-invalid", "true");
    errorEl.textContent = message;
    errorEl.hidden = false;
  } else {
    inputEl.removeAttribute("aria-invalid");
    errorEl.textContent = "";
    errorEl.hidden = true;
  }
}

function showStatusFromQuery(alertBox, params) {
  const durum = params.get("durum");
  const hasNext = Boolean(params.get("next"));

  if (durum === "cikis") {
    renderAlert(alertBox, "success", "Oturumunuz güvenli biçimde sonlandırıldı.");
  } else if (durum === "oturum_bitti") {
    renderAlert(
      alertBox,
      "warning",
      "Oturumunuz sona erdi. Devam etmek için lütfen yeniden giriş yapın."
    );
  } else if (hasNext) {
    renderAlert(alertBox, "info", "Devam etmek için lütfen hesabınızla giriş yapın.");
  }
}

async function initLoginPage() {
  const params = new URLSearchParams(window.location.search);
  const nextParam = params.get("next");
  const session = await initShell();

  if (session && session.authenticated && session.user) {
    window.location.replace(resolveSafeNextUrl(session.user.role, nextParam));
    return;
  }

  const form = document.getElementById("login-form");
  const emailInput = document.getElementById("login-email");
  const passwordInput = document.getElementById("login-password");
  const emailError = document.getElementById("login-email-error");
  const passwordError = document.getElementById("login-password-error");
  const submitBtn = document.getElementById("login-submit");
  const alertBox = document.getElementById("login-alert");

  if (!form || !emailInput || !passwordInput || !submitBtn) return;

  showStatusFromQuery(alertBox, params);

  emailInput.addEventListener("input", () => setFieldError(emailInput, emailError, ""));
  passwordInput.addEventListener("input", () => setFieldError(passwordInput, passwordError, ""));

  let isSubmitting = false;

  form.addEventListener("submit", async (evt) => {
    evt.preventDefault();
    if (isSubmitting) return;

    renderAlert(alertBox, "info", "");

    const email = emailInput.value.trim().toLowerCase();
    const password = passwordInput.value;

    let firstInvalid = null;

    if (!email) {
      setFieldError(emailInput, emailError, "E-posta adresi zorunludur.");
      firstInvalid = firstInvalid || emailInput;
    } else if (!EMAIL_RE.test(email)) {
      setFieldError(emailInput, emailError, "Geçerli bir e-posta adresi giriniz.");
      firstInvalid = firstInvalid || emailInput;
    } else {
      setFieldError(emailInput, emailError, "");
    }

    if (!password) {
      setFieldError(passwordInput, passwordError, "Parola alanı zorunludur.");
      firstInvalid = firstInvalid || passwordInput;
    } else {
      setFieldError(passwordInput, passwordError, "");
    }

    if (firstInvalid) {
      firstInvalid.focus();
      return;
    }

    isSubmitting = true;
    const defaultLabel = submitBtn.textContent;
    submitBtn.disabled = true;
    submitBtn.setAttribute("aria-busy", "true");
    submitBtn.textContent = "Giriş yapılıyor...";

    try {
      const data = await loginUser({ email, password });
      const role = data && data.user ? data.user.role : "student";
      const targetUrl = resolveSafeNextUrl(role, nextParam);
      renderAlert(alertBox, "success", "Giriş başarılı. Yönlendiriliyorsunuz...");
      window.location.assign(targetUrl);
    } catch (err) {
      isSubmitting = false;
      submitBtn.disabled = false;
      submitBtn.removeAttribute("aria-busy");
      submitBtn.textContent = defaultLabel;

      if (err instanceof ApiError) {
        if (err.status === 401) {
          renderAlert(
            alertBox,
            "danger",
            "E-posta adresi veya parola hatalı. Bilgilerinizi kontrol edip tekrar deneyin."
          );
        } else if (err.status === 0) {
          renderAlert(
            alertBox,
            "danger",
            "Sunucuya bağlanılamadı. Ağ bağlantınızı kontrol edip tekrar deneyin."
          );
        } else {
          renderAlert(alertBox, "danger", err.message || "Giriş işlemi tamamlanamadı.");
        }
      } else {
        renderAlert(alertBox, "danger", "Giriş sırasında beklenmeyen bir hata oluştu.");
      }
      passwordInput.focus();
    }
  });
}

initLoginPage();
