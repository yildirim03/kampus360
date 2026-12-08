/**
 * Kampüs360 — GeoServer Proxy Katman Fabrikası ve Kartografik Meta Veriler
 * Tüm WMS/WFS istekleri yalnızca aynı kökenli Flask proxy uç noktalarından geçer.
 * GeoServer adresi veya kimlik bilgileri istemci tarafına asla aktarılmaz.
 *
 * Mevcut SLD stilleri (gis/styles/*.sld) değiştirilmeden okunarak lejantla eşleştirilir.
 */

import { ApiError } from "../core/api.js";

export const WMS_PROXY_URL = "/api/geoserver/wms";
export const WFS_PROXY_URL = "/api/geoserver/wfs";

export const GEOSERVER_LAYERS = Object.freeze({
  campusBoundary: "kampus360:vw_campus_boundary",
  campusBuildings: "kampus360:campus_buildings",
  campusRoads: "kampus360:campus_roads",
  issuesPublic: "kampus360:vw_issues_public",
});

// campus_roads.sld ile birebir uyumlu yaya / araç yolu CQL ayrımları
export const PEDESTRIAN_HIGHWAY_TYPES = Object.freeze([
  "footway",
  "pedestrian",
  "path",
  "steps",
  "cycleway",
]);

export const PEDESTRIAN_ROADS_CQL =
  "highway_type IN ('footway','pedestrian','path','steps','cycleway')";
export const VEHICLE_ROADS_CQL =
  "highway_type NOT IN ('footway','pedestrian','path','steps','cycleway')";

// R-10 onaylı dengeli kampüs SLD stilleriyle birebir uyumlu lejant tanımları
export const CAMPUS_LEGEND_ITEMS = Object.freeze([
  {
    id: "boundary",
    label: "Kampüs Sınırı",
    swatchType: "boundary",
    stroke: "#0F766E",
    fill: "rgba(15, 118, 110, 0.08)",
  },
  {
    id: "buildings",
    label: "Kampüs Binaları",
    swatchType: "polygon",
    stroke: "#52769B",
    fill: "rgba(163, 185, 212, 0.85)",
  },
  {
    id: "vehicleRoads",
    label: "Araç Yolları",
    swatchType: "line",
    stroke: "#C9A36A",
  },
  {
    id: "pedestrianRoads",
    label: "Yaya Yolları",
    swatchType: "dashed-line",
    stroke: "#459B85",
  },
]);

export function createOsmBaseLayer({ visible = true, opacity = 0.9, onTileError, onTileLoad } = {}) {
  const ol = window.ol;
  const source = new ol.source.OSM({
    attributions: [],
    crossOrigin: "anonymous",
  });

  if (typeof onTileError === "function") {
    source.on("tileloaderror", onTileError);
  }
  if (typeof onTileLoad === "function") {
    source.on("tileloadend", onTileLoad);
  }

  return new ol.layer.Tile({
    source,
    visible,
    opacity,
    zIndex: 0,
    properties: {
      id: "osm",
      title: "OpenStreetMap Altlık",
      group: "base",
    },
  });
}

/**
 * Tek görüntü (ImageWMS) GeoServer katmanı üretir.
 * EPSG:3857 görünümünde WMS 1.3.0 (CRS=EPSG:3857, x/y sırası) kullanır;
 * karo sınırlarında bina adı kesilmesini engellemek için ImageWMS tercih edilir.
 */
export function createGeoServerWmsLayer({
  id,
  title,
  layerName,
  cqlFilter = null,
  zIndex = 10,
  visible = true,
  opacity = 1,
  onLoadStart,
  onLoadEnd,
  onLoadError,
}) {
  const ol = window.ol;
  const params = {
    LAYERS: layerName,
    STYLES: "",
    VERSION: "1.3.0",
    FORMAT: "image/png",
    TRANSPARENT: true,
  };
  if (cqlFilter) {
    params.CQL_FILTER = cqlFilter;
  }

  const source = new ol.source.ImageWMS({
    url: WMS_PROXY_URL,
    params,
    ratio: 1,
    hidpi: false,
    crossOrigin: "anonymous",
  });

  if (typeof onLoadStart === "function") {
    source.on("imageloadstart", () => onLoadStart(id));
  }
  if (typeof onLoadEnd === "function") {
    source.on("imageloadend", () => onLoadEnd(id));
  }
  if (typeof onLoadError === "function") {
    source.on("imageloaderror", () => onLoadError(id));
  }

  return new ol.layer.Image({
    source,
    visible,
    opacity,
    zIndex,
    properties: {
      id,
      title,
      layerName,
      group: "campus",
    },
  });
}

export function createCampusReferenceLayers({
  includeOsm = true,
  onOsmError,
  onOsmLoad,
  onWmsLoadStart,
  onWmsLoadEnd,
  onWmsLoadError,
} = {}) {
  const layers = [];

  if (includeOsm) {
    layers.push(
      createOsmBaseLayer({
        visible: true,
        opacity: 0.9,
        onTileError: onOsmError,
        onTileLoad: onOsmLoad,
      })
    );
  }

  layers.push(
    createGeoServerWmsLayer({
      id: "boundary",
      title: "Kampüs Sınırı",
      layerName: GEOSERVER_LAYERS.campusBoundary,
      zIndex: 10,
      visible: true,
      onLoadStart: onWmsLoadStart,
      onLoadEnd: onWmsLoadEnd,
      onLoadError: onWmsLoadError,
    }),
    createGeoServerWmsLayer({
      id: "vehicleRoads",
      title: "Araç Yolları",
      layerName: GEOSERVER_LAYERS.campusRoads,
      cqlFilter: VEHICLE_ROADS_CQL,
      zIndex: 20,
      visible: true,
      onLoadStart: onWmsLoadStart,
      onLoadEnd: onWmsLoadEnd,
      onLoadError: onWmsLoadError,
    }),
    createGeoServerWmsLayer({
      id: "pedestrianRoads",
      title: "Yaya Yolları",
      layerName: GEOSERVER_LAYERS.campusRoads,
      cqlFilter: PEDESTRIAN_ROADS_CQL,
      zIndex: 25,
      visible: true,
      onLoadStart: onWmsLoadStart,
      onLoadEnd: onWmsLoadEnd,
      onLoadError: onWmsLoadError,
    }),
    createGeoServerWmsLayer({
      id: "buildings",
      title: "Kampüs Binaları",
      layerName: GEOSERVER_LAYERS.campusBuildings,
      zIndex: 30,
      visible: true,
      onLoadStart: onWmsLoadStart,
      onLoadEnd: onWmsLoadEnd,
      onLoadError: onWmsLoadError,
    })
  );

  return layers;
}

/**
 * Flask WFS proxy üzerinden EPSG:4326 GeoJSON verisi getirir.
 */
export async function fetchGeoServerWfsGeoJson(layerName, { cqlFilter = null, signal } = {}) {
  const params = new URLSearchParams({
    service: "WFS",
    version: "1.0.0",
    request: "GetFeature",
    typeName: layerName,
    outputFormat: "application/json",
    srsName: "EPSG:4326",
  });
  if (cqlFilter) {
    params.set("cql_filter", cqlFilter);
  }

  let resp;
  try {
    resp = await fetch(`${WFS_PROXY_URL}?${params.toString()}`, {
      method: "GET",
      headers: { Accept: "application/json" },
      credentials: "same-origin",
      signal,
    });
  } catch (err) {
    if (err && err.name === "AbortError") throw err;
    throw new ApiError("Harita servisine bağlanılamadı.", 0, null);
  }

  let data = null;
  try {
    data = await resp.json();
  } catch {
    data = null;
  }

  if (!resp.ok || !data || data.type !== "FeatureCollection") {
    const msg =
      (data && typeof data.error === "string" && data.error) ||
      "Kampüs harita katmanı sunucudan alınamadı.";
    throw new ApiError(msg, resp.status, data);
  }

  return data;
}

function parseGeoServerFeatureId(rawId) {
  if (Number.isInteger(Number(rawId)) && Number(rawId) > 0) {
    return Number(rawId);
  }
  if (typeof rawId === "string" && rawId.includes(".")) {
    const tail = rawId.split(".").pop();
    const parsed = Number(tail);
    if (Number.isInteger(parsed) && parsed > 0) return parsed;
  }
  return null;
}

/**
 * Görünür Kampüs Binaları WMS katmanından GetFeatureInfo (JSON) ile tıklanan binayı sorgular.
 */
export async function fetchWmsBuildingFeatureInfo({
  buildingsLayer,
  coordinate,
  resolution,
  signal,
} = {}) {
  if (!buildingsLayer || !buildingsLayer.getVisible() || !coordinate || !Number.isFinite(resolution)) {
    return null;
  }
  const source = buildingsLayer.getSource();
  if (!source || typeof source.getFeatureInfoUrl !== "function") {
    return null;
  }

  const url = source.getFeatureInfoUrl(coordinate, resolution, "EPSG:3857", {
    INFO_FORMAT: "application/json",
    FEATURE_COUNT: 1,
  });
  if (!url) return null;

  try {
    const resp = await fetch(url, {
      method: "GET",
      headers: { Accept: "application/json" },
      credentials: "same-origin",
      signal,
    });
    if (!resp.ok) return null;
    const data = await resp.json();
    const feat =
      data && Array.isArray(data.features) && data.features.length > 0 ? data.features[0] : null;
    if (!feat) return null;
    const props = feat.properties && typeof feat.properties === "object" ? feat.properties : {};
    return {
      id: parseGeoServerFeatureId(props.id ?? feat.id),
      name: typeof props.name === "string" ? props.name.trim() : "",
      building_type: typeof props.building_type === "string" ? props.building_type.trim() : "",
      osm_id: props.osm_id != null ? String(props.osm_id) : "",
    };
  } catch {
    return null;
  }
}
