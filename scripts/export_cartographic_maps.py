#!/usr/bin/env python3
"""Kampüs360 300 DPI A4 yatay akademik harita çıktısı üreticisi.

Canlı GeoServer WMS katmanları (R-10 SLD stilleri) ile isteğe bağlı
sentetik PostGIS GeoJSON analiz katmanlarını birleştirerek iki adet
yüksek çözünürlüklü (3508x2480 px, 300 DPI) kartografik PNG üretir:
  1. gis/exports/01_esentepe_calisma_alani.png
  2. gis/exports/02_ornek_mekansal_analiz_sentetik.png
"""

from __future__ import annotations

import argparse
import io
import json
import math
import os
import urllib.parse
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

PROJECT_ROOT = Path(__file__).resolve().parent.parent
EXPORTS_DIR = PROJECT_ROOT / "gis" / "exports"

CANVAS_W = 3508
CANVAS_H = 2480
DPI = (300, 300)

MAP_X0 = 165
MAP_Y0 = 280
MAP_W = 2445
MAP_H = 1930

SIDEBAR_X0 = 2645
SIDEBAR_W = 793

BASE_EXTENT_4326 = (30.3205, 40.7350, 30.3422, 40.7492)
R_MERC = 6378137.0

DEFAULT_WMS_URL = os.environ.get(
    "KAMPUS360_GEOSERVER_WMS",
    "http://127.0.0.1:8080/geoserver/kampus360/wms",
)
WMS_LAYERS = ",".join(
    [
        "kampus360:vw_campus_boundary",
        "kampus360:campus_roads",
        "kampus360:campus_buildings",
    ]
)

FONT_REGULAR = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_ITALIC = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Oblique.ttf"
FONT_MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"


def load_font(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size=size)


def lonlat_to_3857(lon: float, lat: float) -> tuple[float, float]:
    x = math.radians(lon) * R_MERC
    y = math.log(math.tan(math.pi / 4.0 + math.radians(lat) / 2.0)) * R_MERC
    return x, y


def x3857_to_lon(x: float) -> float:
    return math.degrees(x / R_MERC)


def y3857_to_lat(y: float) -> float:
    return math.degrees(2.0 * math.atan(math.exp(y / R_MERC)) - math.pi / 2.0)


def fit_extent_3857(
    extent_4326: tuple[float, float, float, float],
    width_px: int,
    height_px: int,
) -> tuple[float, float, float, float]:
    xmin, ymin = lonlat_to_3857(extent_4326[0], extent_4326[1])
    xmax, ymax = lonlat_to_3857(extent_4326[2], extent_4326[3])
    target_ratio = width_px / height_px
    cur_w = xmax - xmin
    cur_h = ymax - ymin
    cur_ratio = cur_w / cur_h
    if cur_ratio < target_ratio:
        new_w = cur_h * target_ratio
        pad = (new_w - cur_w) / 2.0
        xmin -= pad
        xmax += pad
    else:
        new_h = cur_w / target_ratio
        pad = (new_h - cur_h) / 2.0
        ymin -= pad
        ymax += pad
    return xmin, ymin, xmax, ymax


def proj_to_px(
    x: float,
    y: float,
    bbox: tuple[float, float, float, float],
    width_px: int,
    height_px: int,
) -> tuple[float, float]:
    xmin, ymin, xmax, ymax = bbox
    px = (x - xmin) / (xmax - xmin) * width_px
    py = (ymax - y) / (ymax - ymin) * height_px
    return px, py


def fetch_wms_layer(
    wms_url: str,
    bbox_3857: tuple[float, float, float, float],
    width_px: int,
    height_px: int,
) -> Image.Image:
    params = {
        "SERVICE": "WMS",
        "VERSION": "1.3.0",
        "REQUEST": "GetMap",
        "LAYERS": WMS_LAYERS,
        "STYLES": "",
        "CRS": "EPSG:3857",
        "BBOX": f"{bbox_3857[0]:.4f},{bbox_3857[1]:.4f},{bbox_3857[2]:.4f},{bbox_3857[3]:.4f}",
        "WIDTH": str(width_px),
        "HEIGHT": str(height_px),
        "FORMAT": "image/png",
        "TRANSPARENT": "true",
        "FORMAT_OPTIONS": "dpi:240",
    }
    url = f"{wms_url}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"Accept": "image/png"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = resp.read()
    return Image.open(io.BytesIO(data)).convert("RGBA")


def load_geojson(path: Path) -> list[dict]:
    if not path.exists():
        raise FileNotFoundError(f"GeoJSON dosyası bulunamadı: {path}")
    payload = json.loads(path.read_text(encoding="utf-8"))
    return payload.get("features", [])


def ring_to_pixels(
    ring: list[list[float]],
    bbox_3857: tuple[float, float, float, float],
) -> list[tuple[float, float]]:
    pts: list[tuple[float, float]] = []
    for coord in ring:
        mx, my = lonlat_to_3857(float(coord[0]), float(coord[1]))
        pts.append(proj_to_px(mx, my, bbox_3857, MAP_W, MAP_H))
    return pts


def draw_grid_background(bbox_3857: tuple[float, float, float, float]) -> Image.Image:
    base = Image.new("RGBA", (MAP_W, MAP_H), (244, 247, 250, 255))
    draw = ImageDraw.Draw(base)
    lon_ticks = [30.322, 30.326, 30.330, 30.334, 30.338, 30.342]
    lat_ticks = [40.736, 40.739, 40.742, 40.745, 40.748]
    for lon in lon_ticks:
        mx, _ = lonlat_to_3857(lon, 40.742)
        px, _ = proj_to_px(mx, bbox_3857[1], bbox_3857, MAP_W, MAP_H)
        if 0 <= px <= MAP_W:
            draw.line([(px, 0), (px, MAP_H)], fill=(224, 232, 240, 255), width=2)
    for lat in lat_ticks:
        _, my = lonlat_to_3857(30.331, lat)
        _, py = proj_to_px(bbox_3857[0], my, bbox_3857, MAP_W, MAP_H)
        if 0 <= py <= MAP_H:
            draw.line([(0, py), (MAP_W, py)], fill=(224, 232, 240, 255), width=2)
    return base


def draw_density_grid(
    canvas: Image.Image,
    features: list[dict],
    bbox_3857: tuple[float, float, float, float],
) -> Image.Image:
    overlay = Image.new("RGBA", (MAP_W, MAP_H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    styles = {
        "high": ((220, 38, 38, 145), (185, 28, 28, 220)),
        "medium": ((245, 158, 11, 130), (217, 119, 6, 210)),
        "low": ((250, 204, 21, 115), (202, 138, 4, 195)),
    }
    for feat in features:
        level = feat.get("properties", {}).get("density_level", "none")
        if level not in styles:
            continue
        fill_c, stroke_c = styles[level]
        geom = feat.get("geometry") or {}
        gtype = geom.get("type")
        coords = geom.get("coordinates", [])
        polys = coords if gtype == "MultiPolygon" else ([coords] if gtype == "Polygon" else [])
        for poly in polys:
            if not poly:
                continue
            pts = ring_to_pixels(poly[0], bbox_3857)
            if len(pts) >= 3:
                draw.polygon(pts, fill=fill_c, outline=stroke_c, width=3)
    return Image.alpha_composite(canvas, overlay)


def draw_buffers(
    canvas: Image.Image,
    features: list[dict],
    bbox_3857: tuple[float, float, float, float],
) -> Image.Image:
    overlay = Image.new("RGBA", (MAP_W, MAP_H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    for feat in features:
        geom = feat.get("geometry") or {}
        if geom.get("type") != "Polygon":
            continue
        coords = geom.get("coordinates", [])
        if not coords:
            continue
        pts = ring_to_pixels(coords[0], bbox_3857)
        if len(pts) >= 3:
            draw.polygon(pts, fill=(139, 92, 246, 52), outline=(109, 40, 217, 210), width=4)
    return Image.alpha_composite(canvas, overlay)


def draw_issue_points(
    canvas: Image.Image,
    features: list[dict],
    bbox_3857: tuple[float, float, float, float],
) -> Image.Image:
    overlay = Image.new("RGBA", (MAP_W, MAP_H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    status_colors = {
        "open": (239, 68, 68, 255),
        "in_review": (245, 158, 11, 255),
        "planned": (59, 130, 246, 255),
        "resolved": (16, 185, 129, 255),
        "rejected": (100, 116, 139, 255),
    }
    for feat in features:
        geom = feat.get("geometry") or {}
        if geom.get("type") != "Point":
            continue
        lon, lat = geom.get("coordinates", [0.0, 0.0])[:2]
        mx, my = lonlat_to_3857(float(lon), float(lat))
        px, py = proj_to_px(mx, my, bbox_3857, MAP_W, MAP_H)
        props = feat.get("properties", {})
        color = status_colors.get(props.get("status", "open"), (239, 68, 68, 255))
        r_outer = 16
        r_inner = 11
        draw.ellipse(
            [px - r_outer, py - r_outer, px + r_outer, py + r_outer],
            fill=(255, 255, 255, 245),
            outline=(15, 23, 42, 235),
            width=3,
        )
        draw.ellipse(
            [px - r_inner, py - r_inner, px + r_inner, py + r_inner],
            fill=color,
        )
    return Image.alpha_composite(canvas, overlay)


def draw_map_overlays(
    map_img: Image.Image,
    bbox_3857: tuple[float, float, float, float],
    is_synthetic: bool,
) -> Image.Image:
    overlay = Image.new("RGBA", (MAP_W, MAP_H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    # Kuzey oku (sağ üst)
    nx, ny = MAP_W - 145, 45
    draw.rounded_rectangle(
        [nx, ny, nx + 105, ny + 145],
        radius=12,
        fill=(255, 255, 255, 232),
        outline=(51, 65, 85, 210),
        width=2,
    )
    f_n = load_font(FONT_BOLD, 30)
    draw.text((nx + 40, ny + 12), "K", font=f_n, fill=(15, 23, 42, 255))
    cx = nx + 52
    draw.polygon([(cx, ny + 52), (cx - 24, ny + 122), (cx, ny + 102)], fill=(15, 23, 42, 255))
    draw.polygon(
        [(cx, ny + 52), (cx + 24, ny + 122), (cx, ny + 102)],
        fill=(248, 250, 252, 255),
        outline=(15, 23, 42, 255),
        width=2,
    )

    # Matematiksel ölçek çubuğu (sol alt)
    lat_mid = (BASE_EXTENT_4326[1] + BASE_EXTENT_4326[3]) / 2.0
    ground_width_m = (bbox_3857[2] - bbox_3857[0]) * math.cos(math.radians(lat_mid))
    px_per_m = MAP_W / ground_width_m
    bar_500_px = 500.0 * px_per_m
    bx, by = 45, MAP_H - 125
    draw.rounded_rectangle(
        [bx - 20, by - 48, bx + bar_500_px + 95, by + 65],
        radius=10,
        fill=(255, 255, 255, 232),
        outline=(51, 65, 85, 210),
        width=2,
    )
    f_sb = load_font(FONT_BOLD, 21)
    draw.text((bx, by - 38), "Ölçek Çubuğu (Metrik)", font=f_sb, fill=(30, 41, 59, 255))
    seg = bar_500_px / 4.0
    bar_h = 18
    for idx in range(4):
        sx0 = bx + idx * seg
        sx1 = bx + (idx + 1) * seg
        fill = (15, 23, 42, 255) if idx % 2 == 0 else (255, 255, 255, 255)
        draw.rectangle([sx0, by, sx1, by + bar_h], fill=fill, outline=(15, 23, 42, 255), width=2)
    f_lbl = load_font(FONT_REGULAR, 19)
    for label, frac in [("0", 0.0), ("125", 0.25), ("250", 0.5), ("500 m", 1.0)]:
        lx = bx + bar_500_px * frac
        draw.text((lx - 8, by + bar_h + 8), label, font=f_lbl, fill=(15, 23, 42, 255))

    if is_synthetic:
        f_warn = load_font(FONT_BOLD, 24)
        warn_text = "SENTETİK TEST VERİSİ — GERÇEK SAHA VERİSİ DEĞİLDİR"
        tb = draw.textbbox((0, 0), warn_text, font=f_warn)
        tw = tb[2] - tb[0]
        wx = (MAP_W - tw) / 2 - 26
        draw.rounded_rectangle(
            [wx, 24, wx + tw + 52, 74],
            radius=10,
            fill=(185, 28, 28, 232),
            outline=(255, 255, 255, 235),
            width=3,
        )
        draw.text((wx + 26, 35), warn_text, font=f_warn, fill=(255, 255, 255, 255))

    return Image.alpha_composite(map_img, overlay)


def draw_graticule(
    draw: ImageDraw.ImageDraw,
    bbox_3857: tuple[float, float, float, float],
) -> None:
    f_coord = load_font(FONT_MONO, 18)
    lon_ticks = [30.322, 30.326, 30.330, 30.334, 30.338, 30.342]
    lat_ticks = [40.736, 40.739, 40.742, 40.745, 40.748]
    for lon in lon_ticks:
        mx, _ = lonlat_to_3857(lon, 40.742)
        px, _ = proj_to_px(mx, bbox_3857[1], bbox_3857, MAP_W, MAP_H)
        if 40 <= px <= MAP_W - 40:
            gx = MAP_X0 + px
            draw.line([(gx, MAP_Y0 - 10), (gx, MAP_Y0)], fill=(15, 23, 42), width=2)
            draw.line(
                [(gx, MAP_Y0 + MAP_H), (gx, MAP_Y0 + MAP_H + 10)],
                fill=(15, 23, 42),
                width=2,
            )
            lbl = f"{lon:.3f}°D"
            draw.text((gx - 46, MAP_Y0 + MAP_H + 16), lbl, font=f_coord, fill=(51, 65, 85))
    for lat in lat_ticks:
        _, my = lonlat_to_3857(30.331, lat)
        _, py = proj_to_px(bbox_3857[0], my, bbox_3857, MAP_W, MAP_H)
        if 30 <= py <= MAP_H - 30:
            gy = MAP_Y0 + py
            draw.line([(MAP_X0 - 10, gy), (MAP_X0, gy)], fill=(15, 23, 42), width=2)
            lbl = f"{lat:.3f}°K"
            draw.text((MAP_X0 - 102, gy - 11), lbl, font=f_coord, fill=(51, 65, 85))


def draw_swatch_row(
    draw: ImageDraw.ImageDraw,
    x: int,
    y: int,
    label: str,
    fill: tuple[int, int, int],
    outline: tuple[int, int, int] | None = None,
    shape: str = "box",
) -> int:
    f_item = load_font(FONT_REGULAR, 23)
    if shape == "box":
        draw.rectangle(
            [x, y + 3, x + 42, y + 29],
            fill=fill,
            outline=outline or (51, 65, 85),
            width=2,
        )
    elif shape == "line":
        draw.line([(x, y + 16), (x + 42, y + 16)], fill=fill, width=7)
    elif shape == "circle":
        draw.ellipse(
            [x + 9, y + 4, x + 33, y + 28],
            fill=fill,
            outline=outline or (15, 23, 42),
            width=3,
        )
    draw.text((x + 58, y + 2), label, font=f_item, fill=(30, 41, 59))
    return y + 44


def wrap_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.FreeTypeFont,
    max_w: int,
) -> list[str]:
    words = text.split()
    lines: list[str] = []
    cur = ""
    for word in words:
        candidate = f"{cur} {word}".strip()
        bbox = draw.textbbox((0, 0), candidate, font=font)
        if bbox[2] - bbox[0] <= max_w:
            cur = candidate
        else:
            if cur:
                lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def draw_sidebar(
    draw: ImageDraw.ImageDraw,
    is_synthetic: bool,
    counts: dict[str, int] | None = None,
) -> None:
    sx0, sy0 = SIDEBAR_X0, MAP_Y0
    sx1, sy1 = SIDEBAR_X0 + SIDEBAR_W, MAP_Y0 + MAP_H
    draw.rounded_rectangle(
        [sx0, sy0, sx1, sy1],
        radius=12,
        fill=(255, 255, 255),
        outline=(203, 213, 225),
        width=3,
    )

    f_sec = load_font(FONT_BOLD, 28)
    f_sub = load_font(FONT_BOLD, 23)
    f_txt = load_font(FONT_REGULAR, 22)
    f_sm = load_font(FONT_REGULAR, 20)

    cx = sx0 + 36
    cy = sy0 + 34

    draw.text((cx, cy), "HARİTA GÖSTERİMİ (LEJANT)", font=f_sec, fill=(15, 118, 110))
    cy += 48
    draw.line([(cx, cy), (sx1 - 36, cy)], fill=(226, 232, 240), width=2)
    cy += 24

    draw.text((cx, cy), "Temel Kampüs Katmanları (R-10 SLD)", font=f_sub, fill=(15, 23, 42))
    cy += 40
    cy = draw_swatch_row(
        draw, cx, cy, "Esentepe Kampüs Sınırı", (223, 242, 239), (15, 118, 110), "box"
    )
    cy = draw_swatch_row(
        draw, cx, cy, "Kampüs Binaları (OSM)", (163, 185, 212), (82, 118, 155), "box"
    )
    cy = draw_swatch_row(draw, cx, cy, "Araç Yolları", (201, 163, 106), shape="line")
    cy = draw_swatch_row(draw, cx, cy, "Yaya Yolları", (69, 155, 133), shape="line")

    if is_synthetic:
        cy += 22
        draw.text(
            (cx, cy),
            "PostGIS Mekânsal Analiz Katmanları",
            font=f_sub,
            fill=(15, 23, 42),
        )
        cy += 40
        cy = draw_swatch_row(
            draw, cx, cy, "Yüksek Yoğunluk Hücresi", (235, 115, 115), (185, 28, 28), "box"
        )
        cy = draw_swatch_row(
            draw, cx, cy, "Orta Yoğunluk Hücresi", (249, 190, 95), (217, 119, 6), "box"
        )
        cy = draw_swatch_row(
            draw, cx, cy, "Düşük Yoğunluk Hücresi", (252, 228, 128), (202, 138, 4), "box"
        )
        cy = draw_swatch_row(
            draw, cx, cy, "30 m Etki Tamponu (ST_Buffer)", (216, 198, 250), (109, 40, 217), "box"
        )

        cy += 20
        draw.text((cx, cy), "Sentetik Bildirim Durumları", font=f_sub, fill=(15, 23, 42))
        cy += 40
        cy = draw_swatch_row(draw, cx, cy, "Yeni Bildirim (open)", (239, 68, 68), shape="circle")
        cy = draw_swatch_row(
            draw, cx, cy, "İnceleniyor (in_review)", (245, 158, 11), shape="circle"
        )
        cy = draw_swatch_row(draw, cx, cy, "Planlandı (planned)", (59, 130, 246), shape="circle")
        cy = draw_swatch_row(draw, cx, cy, "Çözüldü (resolved)", (16, 185, 129), shape="circle")

        if counts:
            cy += 18
            draw.rounded_rectangle(
                [cx, cy, sx1 - 36, cy + 168],
                radius=10,
                fill=(254, 242, 242),
                outline=(220, 38, 38),
                width=2,
            )
            draw.text((cx + 18, cy + 14), "Sentetik Veri Uyarısı", font=f_sub, fill=(153, 27, 27))
            summary = (
                f"Örnek katmanlarda {counts['issues']} sentetik bildirim, "
                f"{counts['buffers']} adet 30 m tampon ve {counts['grid']} "
                "yoğunluk hücresi yer almaktadır. Gerçek üretim veritabanında "
                "bildirim kaydı sıfırlanmış (0 kayıt) olarak tutulmaktadır."
            )
            ty = cy + 50
            for line in wrap_text(draw, summary, f_sm, SIDEBAR_W - 108):
                draw.text((cx + 18, ty), line, font=f_sm, fill=(127, 29, 29))
                ty += 26
    else:
        cy += 28
        draw.rounded_rectangle(
            [cx, cy, sx1 - 36, cy + 250],
            radius=10,
            fill=(240, 253, 250),
            outline=(15, 118, 110),
            width=2,
        )
        draw.text((cx + 18, cy + 16), "Çalışma Alanı Özeti", font=f_sub, fill=(15, 118, 110))
        info = (
            "Sakarya Üniversitesi Esentepe Kampüsü temel mekânsal "
            "verileri PostGIS 3.4 üzerinde depolanmakta ve GeoServer "
            "WMS 1.3.0 servisi aracılığıyla R-10 kartografik SLD "
            "stilleriyle sunulmaktadır."
        )
        ty = cy + 56
        for line in wrap_text(draw, info, f_txt, SIDEBAR_W - 108):
            draw.text((cx + 18, ty), line, font=f_txt, fill=(19, 78, 74))
            ty += 31

    # Alt teknik künye kutusu
    ky = sy1 - 295
    draw.line([(cx, ky), (sx1 - 36, ky)], fill=(226, 232, 240), width=2)
    ky += 22
    draw.text((cx, ky), "TEKNİK KÜNYE VE KAYNAKÇA", font=f_sec, fill=(15, 118, 110))
    ky += 46
    meta_lines = [
        "Kurum: Sakarya Üniversitesi (Esentepe)",
        "Proje: Kampüs360 — Web CBS Platformu",
        "Projeksiyon: EPSG:3857 (Web Mercator)",
        "Koordinat Gridi: WGS 84 (EPSG:4326)",
        "Servis: GeoServer WMS 1.3.0 (240 DPI)",
        "Çıktı Formatı: A4 Yatay — 300 DPI PNG",
        "Altlık Veri: OpenStreetMap (ODbL 1.0)",
    ]
    for line in meta_lines:
        draw.text((cx, ky), line, font=f_sm, fill=(51, 65, 85))
        ky += 30


def compose_sheet(
    out_path: Path,
    title: str,
    subtitle: str,
    map_img: Image.Image,
    bbox_3857: tuple[float, float, float, float],
    is_synthetic: bool,
    counts: dict[str, int] | None = None,
) -> None:
    sheet = Image.new("RGBA", (CANVAS_W, CANVAS_H), (248, 250, 252, 255))
    sheet.paste(map_img, (MAP_X0, MAP_Y0))

    draw = ImageDraw.Draw(sheet)

    # Dış akademik çerçeve
    draw.rectangle([50, 50, CANVAS_W - 50, CANVAS_H - 50], outline=(15, 23, 42), width=4)

    # Başlık bloğu
    draw.rectangle([75, 75, 92, 235], fill=(15, 118, 110))
    f_title = load_font(FONT_BOLD, 48)
    f_sub = load_font(FONT_REGULAR, 27)
    draw.text((118, 86), title, font=f_title, fill=(15, 23, 42))
    draw.text((118, 152), subtitle, font=f_sub, fill=(71, 85, 105))

    # Sağ üst akademik etiket
    badge_text = "SENTETİK ÖRNEK ANALİZ" if is_synthetic else "ÇALIŞMA ALANI HARİTASI"
    badge_bg = (254, 226, 226) if is_synthetic else (204, 251, 241)
    badge_fg = (153, 27, 27) if is_synthetic else (15, 118, 110)
    f_badge = load_font(FONT_BOLD, 24)
    tb = draw.textbbox((0, 0), badge_text, font=f_badge)
    bw = tb[2] - tb[0] + 44
    bx1 = CANVAS_W - 75
    draw.rounded_rectangle(
        [bx1 - bw, 95, bx1, 155],
        radius=10,
        fill=badge_bg,
        outline=badge_fg,
        width=3,
    )
    draw.text((bx1 - bw + 22, 110), badge_text, font=f_badge, fill=badge_fg)

    draw.line([(75, 252), (CANVAS_W - 75, 252)], fill=(203, 213, 225), width=2)

    # Harita çerçevesi ve gratikül
    draw.rectangle(
        [MAP_X0, MAP_Y0, MAP_X0 + MAP_W, MAP_Y0 + MAP_H],
        outline=(15, 23, 42),
        width=3,
    )
    draw_graticule(draw, bbox_3857)
    draw_sidebar(draw, is_synthetic=is_synthetic, counts=counts)

    # Alt bilgi şeridi
    draw.line([(75, 2310), (CANVAS_W - 75, 2310)], fill=(203, 213, 225), width=2)
    f_foot = load_font(FONT_ITALIC, 21)
    draw.text(
        (80, 2338),
        "Kampüs360 Web CBS | Sakarya Üniversitesi Esentepe Kampüsü (40.742°K, 30.331°D)",
        font=f_foot,
        fill=(71, 85, 105),
    )
    right_foot = (
        "EPSG:4326 / EPSG:3857 | © OpenStreetMap contributors (ODbL 1.0) | 300 DPI (3508×2480)"
    )
    rf_box = draw.textbbox((0, 0), right_foot, font=f_foot)
    draw.text(
        (CANVAS_W - 80 - (rf_box[2] - rf_box[0]), 2338),
        right_foot,
        font=f_foot,
        fill=(71, 85, 105),
    )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.convert("RGB").save(out_path, format="PNG", dpi=DPI, optimize=True)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Kampüs360 300 DPI akademik harita PNG çıktılarını üretir.",
    )
    parser.add_argument(
        "--wms-url",
        default=DEFAULT_WMS_URL,
        help="GeoServer WMS GetMap uç noktası",
    )
    parser.add_argument(
        "--synthetic-dir",
        type=Path,
        required=True,
        help="density_grid.geojson, buffers_30m.geojson ve synthetic_issues.geojson klasörü",
    )
    args = parser.parse_args()

    bbox_3857 = fit_extent_3857(BASE_EXTENT_4326, MAP_W, MAP_H)
    wms_img = fetch_wms_layer(args.wms_url, bbox_3857, MAP_W, MAP_H)

    # 1. Çalışma Alanı Haritası
    bg_1 = draw_grid_background(bbox_3857)
    map_1 = Image.alpha_composite(bg_1, wms_img)
    map_1 = draw_map_overlays(map_1, bbox_3857, is_synthetic=False)
    compose_sheet(
        out_path=EXPORTS_DIR / "01_esentepe_calisma_alani.png",
        title="SAÜ Esentepe Kampüsü Çalışma Alanı Haritası",
        subtitle=(
            "Kampüs360 Web CBS | GeoServer WMS R-10 Katmanları "
            "(Kampüs Sınırı, Binalar, Araç ve Yaya Yolları)"
        ),
        map_img=map_1,
        bbox_3857=bbox_3857,
        is_synthetic=False,
    )

    # 2. Örnek PostGIS Mekânsal Analiz Haritası (Sentetik)
    grid_features = load_geojson(args.synthetic_dir / "density_grid.geojson")
    buffer_features = load_geojson(args.synthetic_dir / "buffers_30m.geojson")
    issue_features = load_geojson(args.synthetic_dir / "synthetic_issues.geojson")

    bg_2 = draw_grid_background(bbox_3857)
    map_2 = draw_density_grid(bg_2, grid_features, bbox_3857)
    map_2 = Image.alpha_composite(map_2, wms_img)
    map_2 = draw_buffers(map_2, buffer_features, bbox_3857)
    map_2 = draw_issue_points(map_2, issue_features, bbox_3857)
    map_2 = draw_map_overlays(map_2, bbox_3857, is_synthetic=True)

    counts = {
        "grid": sum(
            1
            for f in grid_features
            if f.get("properties", {}).get("density_level", "none") != "none"
        ),
        "buffers": len(buffer_features),
        "issues": len(issue_features),
    }
    compose_sheet(
        out_path=EXPORTS_DIR / "02_ornek_mekansal_analiz_sentetik.png",
        title="SAÜ Esentepe Kampüsü — Örnek PostGIS Mekânsal Analiz Haritası",
        subtitle=(
            "Yoğunluk Izgarası, 30 m Etki Tamponları ve Bildirim Durumları "
            "(Sentetik Test Verisi)"
        ),
        map_img=map_2,
        bbox_3857=bbox_3857,
        is_synthetic=True,
        counts=counts,
    )
    print("Üretilen çıktılar:")
    print(f" - {EXPORTS_DIR / '01_esentepe_calisma_alani.png'}")
    print(f" - {EXPORTS_DIR / '02_ornek_mekansal_analiz_sentetik.png'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
