/**
 * Kampüs360 — Merkezi HTTP İstemcisi (Aynı Köken, Bellek İçi CSRF, Güvenli JSON)
 */

let csrfTokenInMemory = null;

export class ApiError extends Error {
  constructor(message, status = 0, payload = null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.payload = payload;
  }
}

export function setCsrfToken(token) {
  csrfTokenInMemory = typeof token === "string" && token.length > 0 ? token : null;
}

export function getCsrfToken() {
  return csrfTokenInMemory;
}

export function clearCsrfToken() {
  csrfTokenInMemory = null;
}

function defaultErrorMessage(status) {
  switch (status) {
    case 400:
      return "Gönderilen bilgiler geçersiz. Lütfen alanları kontrol edin.";
    case 401:
      return "Bu işlem için oturum açmanız gerekiyor.";
    case 403:
      return "Bu işlem için yetkiniz bulunmuyor veya güvenlik doğrulaması başarısız.";
    case 404:
      return "İstenen kayıt veya kaynak bulunamadı.";
    case 413:
      return "Yüklenen dosya boyutu izin verilen sınırı (5 MB) aşıyor.";
    case 422:
      return "Seçilen konum veya veri doğrulanamadı.";
    case 502:
    case 503:
      return "Sunucu veya harita servisine şu anda ulaşılamıyor. Lütfen tekrar deneyin.";
    default:
      return "İşlem sırasında beklenmeyen bir hata oluştu.";
  }
}

export async function apiRequest(path, options = {}) {
  const method = (options.method || "GET").toUpperCase();
  const headers = new Headers(options.headers || {});
  headers.set("Accept", "application/json");

  const isMutating = ["POST", "PUT", "PATCH", "DELETE"].includes(method);
  if (isMutating && csrfTokenInMemory) {
    headers.set("X-CSRF-Token", csrfTokenInMemory);
  }

  let body = options.body;
  if (body !== undefined && body !== null && !(body instanceof FormData) && typeof body !== "string") {
    headers.set("Content-Type", "application/json");
    body = JSON.stringify(body);
  }

  let response;
  try {
    response = await fetch(path, {
      method,
      headers,
      body,
      credentials: "same-origin",
      signal: options.signal,
    });
  } catch (err) {
    if (err && err.name === "AbortError") {
      throw err;
    }
    throw new ApiError("Sunucuya bağlanılamadı. Ağ bağlantınızı kontrol edin.", 0, null);
  }

  let payload = null;
  const contentType = response.headers.get("Content-Type") || "";
  if (contentType.includes("application/json")) {
    try {
      payload = await response.json();
    } catch {
      payload = null;
    }
  }

  if (payload && typeof payload.csrf_token === "string") {
    setCsrfToken(payload.csrf_token);
  }

  if (!response.ok) {
    const message =
      (payload && typeof payload.error === "string" && payload.error) ||
      defaultErrorMessage(response.status);
    if (response.status === 401 && payload && payload.session_expired === true) {
      clearCsrfToken();
      if (typeof window !== "undefined") {
        window.dispatchEvent(new CustomEvent("kampus360:session-expired", { detail: { message } }));
      }
    }
    throw new ApiError(message, response.status, payload);
  }

  return payload;
}
