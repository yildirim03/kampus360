/**
 * Kampüs360 — Kampüs Yapılandırma İstemcisi (/api/campus/config)
 * Sabit veya tahminî kampüs koordinatı kullanılmaz; merkez, sınır (bbox),
 * aktif kategoriler ve adlandırılmış binalar yalnızca sunucudan alınır.
 */

import { apiRequest } from "../core/api.js";

let cachedConfig = null;
let inflightPromise = null;

export async function fetchCampusConfig({ forceRefresh = false } = {}) {
  if (!forceRefresh && cachedConfig) {
    return cachedConfig;
  }
  if (!forceRefresh && inflightPromise) {
    return inflightPromise;
  }

  inflightPromise = apiRequest("/api/campus/config")
    .then((data) => {
      if (!data || !data.campus || !Array.isArray(data.campus.bbox) || data.campus.bbox.length !== 4) {
        throw new Error("Kampüs sınır koordinatları sunucudan eksik döndü.");
      }
      cachedConfig = data;
      return data;
    })
    .finally(() => {
      inflightPromise = null;
    });

  return inflightPromise;
}

export function getCampusExtent3857(campus) {
  if (!window.ol || !campus || !Array.isArray(campus.bbox) || campus.bbox.length !== 4) {
    return null;
  }
  // API EPSG:4326 [minLon, minLat, maxLon, maxLat] döndürür -> EPSG:3857'ye çevrilir
  return window.ol.proj.transformExtent(campus.bbox, "EPSG:4326", "EPSG:3857");
}

export function getCampusCenter3857(campus) {
  if (!window.ol || !campus || !Array.isArray(campus.center) || campus.center.length !== 2) {
    return null;
  }
  return window.ol.proj.fromLonLat(campus.center);
}
