/**
 * Kampüs360 — Kayıt Sayfası Akışı (/kayit)
 * /api/auth/register entegrasyonu, backend ile uyumlu parola ve alan doğrulamaları,
 * çift gönderim engeli ve başarılı kayıt sonrası /harita yönlendirmesi.
 */

import { ApiError } from "../core/api.js";
import { registerUser, resolveSafeNextUrl } from "../core/auth.js";
import { ROUTES } from "../core/constants.js";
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

function validatePassword(password) {
  if (password.length < 8 || password.length > 128) {
    return "Parola 8 ile 128 karakter arasında olmalıdır.";
  }
  if (!/\p{L}/u.test(password) || !/\d/.test(password)) {
    return "Parola en az bir harf ve en az bir rakam içermelidir.";
  }
  return "";
}

async function initRegisterPage() {
  const session = await initShell();

  if (session && session.authenticated && session.user) {
    window.location.replace(resolveSafeNextUrl(session.user.role));
    return;
  }

  const form = document.getElementById("register-form");
  const fullNameInput = document.getElementById("reg-fullname");
  const emailInput = document.getElementById("reg-email");
  const passwordInput = document.getElementById("reg-password");
  const fullNameError = document.getElementById("reg-fullname-error");
  const emailError = document.getElementById("reg-email-error");
  const passwordError = document.getElementById("reg-password-error");
  const submitBtn = document.getElementById("register-submit");
  const alertBox = document.getElementById("register-alert");

  if (!form || !fullNameInput || !emailInput || !passwordInput || !submitBtn) return;

  fullNameInput.addEventListener("input", () => setFieldError(fullNameInput, fullNameError, ""));
  emailInput.addEventListener("input", () => setFieldError(emailInput, emailError, ""));
  passwordInput.addEventListener("input", () => setFieldError(passwordInput, passwordError, ""));

  let isSubmitting = false;

  form.addEventListener("submit", async (evt) => {
    evt.preventDefault();
    if (isSubmitting) return;

    renderAlert(alertBox, "info", "");

    const fullName = fullNameInput.value.trim();
    const email = emailInput.value.trim().toLowerCase();
    const password = passwordInput.value;

    let firstInvalid = null;

    if (fullName.length < 2 || fullName.length > 120) {
      setFieldError(
        fullNameInput,
        fullNameError,
        "Ad soyad en az 2, en fazla 120 karakter olmalıdır."
      );
      firstInvalid = firstInvalid || fullNameInput;
    } else {
      setFieldError(fullNameInput, fullNameError, "");
    }

    if (!email || email.length > 255 || !EMAIL_RE.test(email)) {
      setFieldError(emailInput, emailError, "Geçerli bir e-posta adresi giriniz.");
      firstInvalid = firstInvalid || emailInput;
    } else {
      setFieldError(emailInput, emailError, "");
    }

    const pwErr = validatePassword(password);
    if (pwErr) {
      setFieldError(passwordInput, passwordError, pwErr);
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
    submitBtn.textContent = "Hesap oluşturuluyor...";

    try {
      await registerUser({
        full_name: fullName,
        email,
        password,
      });
      renderAlert(
        alertBox,
        "success",
        "Hesabınız oluşturuldu. Kampüs haritasına yönlendiriliyorsunuz..."
      );
      window.location.assign(ROUTES.map);
    } catch (err) {
      isSubmitting = false;
      submitBtn.disabled = false;
      submitBtn.removeAttribute("aria-busy");
      submitBtn.textContent = defaultLabel;

      if (err instanceof ApiError) {
        if (err.status === 409) {
          setFieldError(
            emailInput,
            emailError,
            "Bu e-posta adresi ile zaten bir hesap kayıtlı."
          );
          renderAlert(
            alertBox,
            "danger",
            "Bu e-posta adresi ile zaten bir hesap mevcuttur. Mevcut hesabınızla giriş yapabilirsiniz."
          );
          emailInput.focus();
        } else if (err.status === 0) {
          renderAlert(
            alertBox,
            "danger",
            "Sunucuya bağlanılamadı. Ağ bağlantınızı kontrol edip tekrar deneyin."
          );
        } else {
          renderAlert(alertBox, "danger", err.message || "Kayıt işlemi tamamlanamadı.");
        }
      } else {
        renderAlert(alertBox, "danger", "Kayıt sırasında beklenmeyen bir hata oluştu.");
      }
    }
  });
}

initRegisterPage();
