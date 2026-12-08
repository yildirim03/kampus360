#!/usr/bin/env python3
"""QGIS 3.44 (PyQGIS) ile yüksek çözünürlüklü (300 DPI) akademik harita çıktıları üretir.

Çalıştırma (Windows QGIS 3.44.15):
  "C:\\Program Files\\QGIS 3.44.15\\bin\\python-qgis-ltr.bat" scripts\\export_qgis_maps.py
"""

from __future__ import annotations

import argparse
import shutil
import sys
import tempfile
from pathlib import Path

from qgis.core import (
    QgsApplication,
    QgsCategorizedSymbolRenderer,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsFillSymbol,
    QgsLayoutExporter,
    QgsLayoutItemLabel,
    QgsLayoutItemLegend,
    QgsLayoutItemMap,
    QgsLayoutItemScaleBar,
    QgsLayoutItemShape,
    QgsLayoutPoint,
    QgsLayoutSize,
    QgsLegendStyle,
    QgsLineSymbol,
    QgsMarkerSymbol,
    QgsPalLayerSettings,
    QgsPrintLayout,
    QgsProject,
    QgsRectangle,
    QgsRendererCategory,
    QgsTextBufferSettings,
    QgsTextFormat,
    QgsUnitTypes,
    QgsVectorLayer,
    QgsVectorLayerSimpleLabeling,
)
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QColor, QFont


def _style_boundary(layer: QgsVectorLayer) -> None:
    symbol = QgsFillSymbol.createSimple(
        {
            "color": "15,118,110,16",
            "outline_color": "#0F766E",
            "outline_style": "dash",
            "outline_width": "0.75",
            "outline_width_unit": "MM",
        }
    )
    layer.renderer().setSymbol(symbol)


def _style_buildings(layer: QgsVectorLayer, *, show_labels: bool = True) -> None:
    symbol = QgsFillSymbol.createSimple(
        {
            "color": "#A3B9D4",
            "outline_color": "#52769B",
            "outline_width": "0.30",
            "outline_width_unit": "MM",
        }
    )
    layer.renderer().setSymbol(symbol)

    if not show_labels:
        layer.setLabelsEnabled(False)
        return

    label_settings = QgsPalLayerSettings()
    label_settings.fieldName = "name"
    label_settings.enabled = True
    label_settings.scaleVisibility = True
    label_settings.maximumScale = 100
    label_settings.minimumScale = 12000

    text_format = QgsTextFormat()
    font = QFont("Arial", 7)
    font.setBold(True)
    text_format.setFont(font)
    text_format.setSize(7)
    text_format.setColor(QColor("#0F172A"))

    buf = QgsTextBufferSettings()
    buf.setEnabled(True)
    buf.setSize(0.8)
    buf.setColor(QColor("#FFFFFF"))
    text_format.setBuffer(buf)

    label_settings.setFormat(text_format)
    layer.setLabeling(QgsVectorLayerSimpleLabeling(label_settings))
    layer.setLabelsEnabled(True)


def _style_vehicle_roads(layer: QgsVectorLayer) -> None:
    symbol = QgsLineSymbol.createSimple(
        {
            "line_color": "#C9A36A",
            "line_style": "solid",
            "line_width": "0.65",
            "line_width_unit": "MM",
            "capstyle": "round",
            "joinstyle": "round",
        }
    )
    layer.renderer().setSymbol(symbol)


def _style_pedestrian_roads(layer: QgsVectorLayer) -> None:
    symbol = QgsLineSymbol.createSimple(
        {
            "line_color": "#459B85",
            "line_style": "dash",
            "line_width": "0.50",
            "line_width_unit": "MM",
            "capstyle": "round",
            "joinstyle": "round",
        }
    )
    layer.renderer().setSymbol(symbol)


def _style_density_grid(layer: QgsVectorLayer) -> None:
    cats = []
    specs = (
        ("high", "Yüksek Yoğunluk (>= 4 aktif)", "185,28,28,125", "#7F1D1D"),
        ("medium", "Orta Yoğunluk (2-3 aktif)", "249,115,22,105", "#9A3412"),
        ("low", "Düşük Yoğunluk (1 aktif)", "250,204,21,95", "#A16207"),
        ("none", "Çözülen / Pasif Kayıtlı Hücre", "148,163,184,70", "#64748B"),
    )
    for val, label, fill_rgba, stroke_hex in specs:
        sym = QgsFillSymbol.createSimple(
            {
                "color": fill_rgba,
                "outline_color": stroke_hex,
                "outline_width": "0.35",
                "outline_width_unit": "MM",
            }
        )
        cats.append(QgsRendererCategory(val, sym, label))
    layer.setRenderer(QgsCategorizedSymbolRenderer("density_level", cats))


def _style_buffers_30m(layer: QgsVectorLayer) -> None:
    sym = QgsFillSymbol.createSimple(
        {
            "color": "96,165,250,55",
            "outline_color": "#2563EB",
            "outline_width": "0.45",
            "outline_width_unit": "MM",
        }
    )
    layer.renderer().setSymbol(sym)


def _style_synthetic_points(layer: QgsVectorLayer) -> None:
    cats = []
    specs = (
        ("open", "Yeni (Sentetik Test)", "#2563EB"),
        ("in_review", "İnceleniyor (Sentetik Test)", "#F59E0B"),
        ("planned", "Planlandı (Sentetik Test)", "#8B5CF6"),
        ("resolved", "Çözüldü (Sentetik Test)", "#10B981"),
    )
    for val, label, color_hex in specs:
        sym = QgsMarkerSymbol.createSimple(
            {
                "name": "circle",
                "color": color_hex,
                "outline_color": "#FFFFFF",
                "outline_width": "0.45",
                "size": "3.2",
            }
        )
        cats.append(QgsRendererCategory(val, sym, label))
    layer.setRenderer(QgsCategorizedSymbolRenderer("status", cats))


def _add_label(
    layout: QgsPrintLayout,
    text: str,
    x: float,
    y: float,
    w: float,
    h: float,
    *,
    size: int = 10,
    bold: bool = False,
    color: str = "#0F172A",
    align: Qt.AlignmentFlag = Qt.AlignLeft,
    bg_color: str | None = None,
) -> QgsLayoutItemLabel:
    lbl = QgsLayoutItemLabel(layout)
    lbl.setText(text)
    font = QFont("Arial", size)
    font.setBold(bold)
    lbl.setFont(font)
    lbl.setFontColor(QColor(color))
    lbl.setHAlign(align)
    lbl.setVAlign(Qt.AlignVCenter)
    lbl.attemptMove(QgsLayoutPoint(x, y, QgsUnitTypes.LayoutMillimeters))
    lbl.attemptResize(QgsLayoutSize(w, h, QgsUnitTypes.LayoutMillimeters))
    if bg_color:
        lbl.setBackgroundEnabled(True)
        lbl.setBackgroundColor(QColor(bg_color))
    layout.addLayoutItem(lbl)
    return lbl


def _export_layout(
    project: QgsProject,
    layers: list[QgsVectorLayer],
    out_png: Path,
    *,
    title: str,
    subtitle: str,
    footer_note: str,
    extent_3857: QgsRectangle,
) -> None:
    layout = QgsPrintLayout(project)
    layout.initializeDefaults()
    layout.setName(out_png.stem)
    page = layout.pageCollection().page(0)
    page.setPageSize("A4", page.Orientation.Landscape)

    # Üst kurumsal lacivert başlık şeridi
    header_bg = QgsLayoutItemShape(layout)
    header_bg.setShapeType(QgsLayoutItemShape.Rectangle)
    header_sym = QgsFillSymbol.createSimple({"color": "#142B49", "outline_style": "no"})
    header_bg.setSymbol(header_sym)
    header_bg.attemptMove(QgsLayoutPoint(0, 0, QgsUnitTypes.LayoutMillimeters))
    header_bg.attemptResize(QgsLayoutSize(297, 22, QgsUnitTypes.LayoutMillimeters))
    layout.addLayoutItem(header_bg)

    _add_label(
        layout,
        title,
        10,
        2,
        220,
        9,
        size=13,
        bold=True,
        color="#FFFFFF",
    )
    _add_label(
        layout,
        subtitle,
        10,
        11.5,
        235,
        8,
        size=8.5,
        bold=False,
        color="#CBD5E1",
    )
    _add_label(
        layout,
        "Kampüs360 · Web CBS",
        238,
        5,
        50,
        11,
        size=9.5,
        bold=True,
        color="#93C5FD",
        align=Qt.AlignRight,
    )

    # Sol ana harita çerçevesi
    map_item = QgsLayoutItemMap(layout)
    map_item.attemptMove(QgsLayoutPoint(8, 26, QgsUnitTypes.LayoutMillimeters))
    map_item.attemptResize(QgsLayoutSize(212, 166, QgsUnitTypes.LayoutMillimeters))
    map_item.setLayers(layers)
    map_item.setCrs(QgsCoordinateReferenceSystem("EPSG:3857"))
    map_item.setExtent(extent_3857)
    map_item.setFrameEnabled(True)
    map_item.setFrameStrokeColor(QColor("#CBD5E1"))
    map_item.setFrameStrokeWidth(
        map_item.frameStrokeWidth().__class__(0.35, QgsUnitTypes.LayoutMillimeters)
    )
    map_item.setBackgroundEnabled(True)
    map_item.setBackgroundColor(QColor("#F8FAFC"))
    layout.addLayoutItem(map_item)

    # Sağ bilgi ve lejant paneli
    panel_bg = QgsLayoutItemShape(layout)
    panel_bg.setShapeType(QgsLayoutItemShape.Rectangle)
    panel_bg.setSymbol(
        QgsFillSymbol.createSimple(
            {"color": "#FFFFFF", "outline_color": "#CBD5E1", "outline_width": "0.35"}
        )
    )
    panel_bg.attemptMove(QgsLayoutPoint(224, 26, QgsUnitTypes.LayoutMillimeters))
    panel_bg.attemptResize(QgsLayoutSize(65, 166, QgsUnitTypes.LayoutMillimeters))
    layout.addLayoutItem(panel_bg)

    # Kuzey oku (sağ üst)
    _add_label(
        layout,
        "N\n▲",
        273,
        29,
        12,
        14,
        size=11,
        bold=True,
        color="#142B49",
        align=Qt.AlignCenter,
    )

    # Lejant
    legend = QgsLayoutItemLegend(layout)
    legend.setTitle("Harita Lejantı")
    legend.setLinkedMap(map_item)
    legend.setAutoUpdateModel(False)
    root = legend.model().rootGroup()
    root.removeAllChildren()
    for lyr in layers:
        root.addLayer(lyr)
    legend.setStyleFont(QgsLegendStyle.Title, QFont("Arial", 9.5, QFont.Bold))
    legend.setStyleFont(QgsLegendStyle.Subgroup, QFont("Arial", 8, QFont.Bold))
    legend.setStyleFont(QgsLegendStyle.SymbolLabel, QFont("Arial", 7.5))
    legend.attemptMove(QgsLayoutPoint(227, 30, QgsUnitTypes.LayoutMillimeters))
    legend.attemptResize(QgsLayoutSize(59, 122, QgsUnitTypes.LayoutMillimeters))
    layout.addLayoutItem(legend)

    # Ölçek çubuğu
    scalebar = QgsLayoutItemScaleBar(layout)
    scalebar.setLinkedMap(map_item)
    scalebar.setStyle("Single Box")
    scalebar.setUnits(QgsUnitTypes.DistanceMeters)
    scalebar.setNumberOfSegments(3)
    scalebar.setNumberOfSegmentsLeft(0)
    scalebar.setUnitsPerSegment(200)
    scalebar.setUnitLabel("m")
    scalebar.setFont(QFont("Arial", 7.5))
    scalebar.attemptMove(QgsLayoutPoint(227, 168, QgsUnitTypes.LayoutMillimeters))
    scalebar.attemptResize(QgsLayoutSize(58, 16, QgsUnitTypes.LayoutMillimeters))
    layout.addLayoutItem(scalebar)

    # Alt bilgi satırı
    _add_label(
        layout,
        footer_note,
        8,
        196,
        281,
        10,
        size=7.5,
        color="#475569",
    )

    exporter = QgsLayoutExporter(layout)
    settings = QgsLayoutExporter.ImageExportSettings()
    settings.dpi = 300
    out_png.parent.mkdir(parents=True, exist_ok=True)
    res = exporter.exportToImage(str(out_png), settings)
    if res != QgsLayoutExporter.Success:
        raise RuntimeError(f"Harita çıktısı üretilemedi ({out_png}): kod {res}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Kampüs360 QGIS 300 DPI harita çıktıları")
    parser.add_argument(
        "--synthetic-dir",
        default="",
        help="İsteğe bağlı sentetik GeoJSON önizleme klasörü",
    )
    args = parser.parse_args()

    project_root = Path(__file__).resolve().parents[1]
    src_gpkg = project_root / "gis" / "processed" / "esentepe_kampus.gpkg"
    exports_dir = project_root / "gis" / "exports"

    if not src_gpkg.is_file():
        print(f"HATA: GeoPackage bulunamadı: {src_gpkg}", file=sys.stderr)
        return 1

    with tempfile.TemporaryDirectory(prefix="kampus360_export_") as tmpdir:
        work_dir = Path(tmpdir)
        work_gpkg = work_dir / "esentepe_kampus.gpkg"
        shutil.copy2(src_gpkg, work_gpkg)

        qgs = QgsApplication([], False)
        qgs.initQgis()
        try:
            project = QgsProject.instance()
            project.clear()
            crs_3857 = QgsCoordinateReferenceSystem("EPSG:3857")
            crs_4326 = QgsCoordinateReferenceSystem("EPSG:4326")
            project.setCrs(crs_3857)

            xform = QgsCoordinateTransform(crs_4326, crs_3857, project)
            extent_3857 = xform.transformBoundingBox(
                QgsRectangle(30.3208, 40.7350, 30.3422, 40.7492)
            )

            def load_gpkg(tbl: str, label: str) -> QgsVectorLayer:
                v = QgsVectorLayer(f"{work_gpkg}|layername={tbl}", label, "ogr")
                if not v.isValid():
                    raise RuntimeError(f"Katman yüklenemedi: {tbl}")
                project.addMapLayer(v, False)
                return v

            # Çıktı 1: SAÜ Esentepe Çalışma Alanı Haritası
            ped_1 = load_gpkg("campus_roads_pedestrian", "Yaya Yolları (62)")
            veh_1 = load_gpkg("campus_roads_vehicle", "Araç Yolları (102)")
            bld_1 = load_gpkg("campus_buildings", "Kampüs Binaları (181)")
            bnd_1 = load_gpkg("campus_boundary", "Kampüs Sınırı (129.19 ha)")
            _style_pedestrian_roads(ped_1)
            _style_vehicle_roads(veh_1)
            _style_buildings(bld_1, show_labels=True)
            _style_boundary(bnd_1)

            out_study = exports_dir / "01_esentepe_calisma_alani.png"
            _export_layout(
                project,
                [ped_1, veh_1, bld_1, bnd_1],
                out_study,
                title="SAÜ Esentepe Kampüsü — Çalışma Alanı Haritası",
                subtitle=(
                    "Doğrulanmış OpenStreetMap & PostGIS Temel Katmanları "
                    "(181 Bina, 164 Yol, 129.19 ha)"
                ),
                footer_note=(
                    "KRS: WGS 84 (Depolama EPSG:4326) / Web Mercator (EPSG:3857) · "
                    "Veri Kaynağı: © OpenStreetMap contributors (ODbL 1.0) · "
                    "Akademik pilot proje çıktısıdır; resmî üniversite haritası değildir."
                ),
                extent_3857=extent_3857,
            )
            print(f"[OK] {out_study}")

            # Çıktı 2: Örnek PostGIS Mekânsal Analiz Haritası [SENTETİK TEST VERİSİ]
            if args.synthetic_dir:
                sdir = Path(args.synthetic_dir)
                pts_src = sdir / "synthetic_issues.geojson"
                buf_src = sdir / "buffers_30m.geojson"
                grd_src = sdir / "density_grid.geojson"
                if pts_src.is_file() and buf_src.is_file() and grd_src.is_file():
                    pts_dst = work_dir / "synthetic_issues.geojson"
                    buf_dst = work_dir / "buffers_30m.geojson"
                    grd_dst = work_dir / "density_grid.geojson"
                    shutil.copy2(pts_src, pts_dst)
                    shutil.copy2(buf_src, buf_dst)
                    shutil.copy2(grd_src, grd_dst)

                    pts_l = QgsVectorLayer(str(pts_dst), "Örnek Sorun Noktaları", "ogr")
                    buf_l = QgsVectorLayer(str(buf_dst), "30 m Metrik Tamponlar", "ogr")
                    grd_l = QgsVectorLayer(str(grd_dst), "100 m Yoğunluk Izgarası", "ogr")
                    ped_2 = load_gpkg("campus_roads_pedestrian", "Yaya Yolları")
                    veh_2 = load_gpkg("campus_roads_vehicle", "Araç Yolları")
                    bld_2 = load_gpkg("campus_buildings", "Kampüs Binaları")
                    bnd_2 = load_gpkg("campus_boundary", "Kampüs Sınırı")

                    for lyr in (pts_l, buf_l, grd_l):
                        if not lyr.isValid():
                            raise RuntimeError(f"Analiz GeoJSON katmanı geçersiz: {lyr.name()}")
                        project.addMapLayer(lyr, False)

                    _style_synthetic_points(pts_l)
                    _style_buffers_30m(buf_l)
                    _style_density_grid(grd_l)
                    _style_pedestrian_roads(ped_2)
                    _style_vehicle_roads(veh_2)
                    _style_buildings(bld_2, show_labels=False)
                    _style_boundary(bnd_2)

                    out_analysis = exports_dir / "02_ornek_mekansal_analiz_sentetik.png"
                    _export_layout(
                        project,
                        [pts_l, buf_l, grd_l, ped_2, veh_2, bld_2, bnd_2],
                        out_analysis,
                        title=(
                            "SAÜ Esentepe — Örnek Mekânsal Analiz Haritası "
                            "[SENTETİK TEST VERİSİ]"
                        ),
                        subtitle=(
                            "[SENTETİK TEST VERİSİ — GERÇEK SAHA VERİSİ DEĞİLDİR] · "
                            "PostGIS EPSG:32636 100 m Yoğunluk Izgarası + 30 m Tampon Bölgeleri"
                        ),
                        footer_note=(
                            "KRS: Hesaplama EPSG:32636 (UTM 36N) / Sunum EPSG:3857 · "
                            "Veri: © OpenStreetMap contributors (ODbL 1.0) · "
                            "Bu haritadaki sorun kayıtları yalnızca akademik demo içindir."
                        ),
                        extent_3857=extent_3857,
                    )
                    print(f"[OK] {out_analysis}")
        finally:
            qgs.exitQgis()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
