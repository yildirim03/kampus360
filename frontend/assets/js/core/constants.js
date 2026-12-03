/**
 * Kampüs360 — Ortak Sabitler, Durum Eşlemeleri ve Sayfa Yolları
 */

export const ROUTES = Object.freeze({
  home: "/",
  login: "/giris",
  register: "/kayit",
  map: "/harita",
  myIssues: "/bildirimlerim",
  adminDashboard: "/yonetim",
  adminIssues: "/yonetim/bildirimler",
  adminAnalysis: "/yonetim/analiz",
  adminPriority: "/yonetim/oncelikler",
});

export const ISSUE_STATUSES = Object.freeze({
  open: {
    code: "open",
    label: "Yeni",
    icon: "circle-dot",
    accent: "#2563EB",
    badgeClass: "status-badge status-badge--open",
  },
  in_review: {
    code: "in_review",
    label: "İnceleniyor",
    icon: "clock",
    accent: "#F59E0B",
    badgeClass: "status-badge status-badge--in_review",
  },
  planned: {
    code: "planned",
    label: "Planlandı",
    icon: "calendar",
    accent: "#8B5CF6",
    badgeClass: "status-badge status-badge--planned",
  },
  resolved: {
    code: "resolved",
    label: "Çözüldü",
    icon: "circle-check",
    accent: "#10B981",
    badgeClass: "status-badge status-badge--resolved",
  },
  rejected: {
    code: "rejected",
    label: "Reddedildi",
    icon: "circle-x",
    accent: "#EF4444",
    badgeClass: "status-badge status-badge--rejected",
  },
});

export const ACADEMIC_DISCLAIMER =
  "Akademik pilot proje · Resmî üniversite hizmeti değildir.";

export const OSM_ATTRIBUTION = "© OpenStreetMap contributors (ODbL 1.0)";
