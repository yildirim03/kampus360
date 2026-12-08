#!/usr/bin/env python3
"""QGIS 3.44 (PyQGIS) ile Kampüs360 proje dosyasını (.qgz) oluşturur ve geometriyi doğrular.

Çalıştırma (Windows QGIS 3.44.15):
  "C:\\Program Files\\QGIS 3.44.15\\bin\\python-qgis-ltr.bat" scripts\\build_qgis_project.py

Not:
  WSL UNC (\\\\wsl.localhost\\...) üzerinde Windows SQLite dosya kilidi desteklenmediğinden,
  betik UNC yolu algıladığında GeoPackage'i geçici yerel NTFS dizininde birebir aynı göreli
  klasör yapısıyla açar, gerçek QGIS 3.44 motoruyla doğrular ve üretilen `.qgz` dosyasını
  göreli katman yollarıyla (`../processed/esentepe_kampus.gpkg`) proje dizinine kaydeder.
"""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
from pathlib import Path

from qgis.core import (
    QgsApplication,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsFillSymbol,
    QgsLineSymbol,
    QgsPalLayerSettings,
    QgsProject,
    QgsRasterLayer,
    QgsRectangle,
    QgsReferencedRectangle,
    QgsTextBufferSettings,
    QgsTextFormat,
    QgsVectorLayer,
    QgsVectorLayerSimpleLabeling,
)
from qgis.PyQt.QtGui import QColor, QFont


def _style_boundary(layer: QgsVectorLayer) -> None:
    symbol = QgsFillSymbol.createSimple(
        {
            "color": "220,38,38,18",
            "outline_color": "#DC2626",
            "outline_style": "dash",
            "outline_width": "0.95",
            "outline_width_unit": "MM",
        }
    )
    layer.renderer().setSymbol(symbol)


def _style_buildings(layer: QgsVectorLayer) -> None:
    symbol = QgsFillSymbol.createSimple(
        {
            "color": "59,130,246,185",
            "outline_color": "#1E3A8A",
            "outline_style": "solid",
            "outline_width": "0.35",
            "outline_width_unit": "MM",
        }
    )
    layer.renderer().setSymbol(symbol)

    # Mevcut OSM bina adları için beyaz haleli (buffer) okunaklı etiketler
    label_settings = QgsPalLayerSettings()
    label_settings.fieldName = "name"
    label_settings.enabled = True
    label_settings.scaleVisibility = True
    label_settings.maximumScale = 100
    label_settings.minimumScale = 12000

    text_format = QgsTextFormat()
    font = QFont("Arial", 8)
    font.setBold(True)
    text_format.setFont(font)
    text_format.setSize(8)
    text_format.setColor(QColor("#0F172A"))

    buf = QgsTextBufferSettings()
    buf.setEnabled(True)
    buf.setSize(0.9)
    buf.setColor(QColor("#FFFFFF"))
    text_format.setBuffer(buf)

    label_settings.setFormat(text_format)
    layer.setLabeling(QgsVectorLayerSimpleLabeling(label_settings))
    layer.setLabelsEnabled(True)


def _style_vehicle_roads(layer: QgsVectorLayer) -> None:
    symbol = QgsLineSymbol.createSimple(
        {
            "line_color": "#D97706",
            "line_style": "solid",
            "line_width": "0.85",
            "line_width_unit": "MM",
            "capstyle": "round",
            "joinstyle": "round",
        }
    )
    layer.renderer().setSymbol(symbol)


def _style_pedestrian_roads(layer: QgsVectorLayer) -> None:
    symbol = QgsLineSymbol.createSimple(
        {
            "line_color": "#059669",
            "line_style": "dash",
            "line_width": "0.60",
            "line_width_unit": "MM",
            "capstyle": "round",
            "joinstyle": "round",
        }
    )
    layer.renderer().setSymbol(symbol)


def _check_layer_validity_qgis(layer: QgsVectorLayer) -> dict[str, int]:
    """QGIS GEOS geometri motoruyla her unsurun geçerliliğini denetler."""
    total = 0
    valid = 0
    invalid = 0
    empty = 0
    for feat in layer.getFeatures():
        total += 1
        geom = feat.geometry()
        if geom is None or geom.isEmpty():
            empty += 1
            invalid += 1
            continue
        errors = geom.validateGeometry()
        if len(errors) == 0 and geom.isGeosValid():
            valid += 1
        else:
            invalid += 1
    return {"total": total, "valid": valid, "invalid": invalid, "empty": empty}


def main() -> int:
    project_root = Path(__file__).resolve().parents[1]
    src_gpkg = project_root / "gis" / "processed" / "esentepe_kampus.gpkg"
    dst_qgz = project_root / "gis" / "qgis" / "kampus360_esentepe.qgz"
    report_path = project_root / "gis" / "processed" / "qgis_validity_report.json"

    if not src_gpkg.is_file():
        print(f"HATA: GeoPackage bulunamadı: {src_gpkg}", file=sys.stderr)
        return 1

    dst_qgz.parent.mkdir(parents=True, exist_ok=True)

    # UNC yolunda SQLite kilit hatasını önlemek için aynı göreli yapıyla yerel temp dizin kullan
    with tempfile.TemporaryDirectory(prefix="kampus360_qgis_") as tmpdir:
        work_root = Path(tmpdir)
        work_gpkg = work_root / "gis" / "processed" / "esentepe_kampus.gpkg"
        work_qgz = work_root / "gis" / "qgis" / "kampus360_esentepe.qgz"
        work_gpkg.parent.mkdir(parents=True, exist_ok=True)
        work_qgz.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_gpkg, work_gpkg)

        qgs = QgsApplication([], False)
        qgs.initQgis()
        try:
            project = QgsProject.instance()
            project.clear()
            project.setTitle("Kampüs360 — SAÜ Esentepe Kampüsü")

            # Göreli yol kaydı: .qgz içindeki katman yolu ../processed/esentepe_kampus.gpkg olur
            project.writeEntryBool("Paths", "/Absolute", False)

            crs_3857 = QgsCoordinateReferenceSystem("EPSG:3857")
            crs_4326 = QgsCoordinateReferenceSystem("EPSG:4326")
            project.setCrs(crs_3857)

            layer_specs = [
                (
                    "campus_roads_pedestrian",
                    "Yaya Yolları ve Yürüyüş Güzergâhları",
                    _style_pedestrian_roads,
                ),
                ("campus_roads_vehicle", "Araç Yolları", _style_vehicle_roads),
                ("campus_buildings", "Kampüs Binaları", _style_buildings),
                ("campus_boundary", "Kampüs Sınırı (SAÜ Esentepe)", _style_boundary),
            ]

            validity_summary: dict[str, dict[str, int]] = {}
            loaded_layers: list[QgsVectorLayer] = []

            for table_name, display_name, styler in layer_specs:
                uri = f"{work_gpkg}|layername={table_name}"
                vlayer = QgsVectorLayer(uri, display_name, "ogr")
                if not vlayer.isValid():
                    raise RuntimeError(f"QGIS katmanı yüklenemedi: {uri}")

                styler(vlayer)
                validity_summary[table_name] = _check_layer_validity_qgis(vlayer)
                loaded_layers.append(vlayer)

            # OpenStreetMap standart altlık haritası (en altta)
            osm_uri = (
                "type=xyz&url=https://tile.openstreetmap.org/%7Bz%7D/%7Bx%7D/%7By%7D.png"
                "&zmax=19&zmin=0"
            )
            osm_layer = QgsRasterLayer(osm_uri, "OpenStreetMap Altlık", "wms")

            # Katmanları açıkça yukarıdan aşağıya doğru katman ağacına ekle:
            # 1. Yaya yolları -> 2. Araç yolları -> 3. Kampüs binaları
            # -> 4. Kampüs sınırı -> 5. OSM altlık
            root = project.layerTreeRoot()
            for vlayer in loaded_layers:
                project.addMapLayer(vlayer, False)
                root.addLayer(vlayer)
            if osm_layer.isValid():
                project.addMapLayer(osm_layer, False)
                root.addLayer(osm_layer)

            # Varsayılan harita görünüm kapsamını SAÜ Esentepe Kampüsü'ne odakla
            wgs_rect = QgsRectangle(30.3205, 40.7350, 30.3422, 40.7492)
            xform = QgsCoordinateTransform(crs_4326, crs_3857, project)
            merc_rect = xform.transformBoundingBox(wgs_rect)
            ref_rect = QgsReferencedRectangle(merc_rect, crs_3857)
            project.viewSettings().setDefaultViewExtent(ref_rect)
            project.viewSettings().setPresetFullExtent(ref_rect)

            ok = project.write(str(work_qgz))
            if not ok:
                raise RuntimeError(f"QGIS proje dosyası yazılamadı: {work_qgz}")

            shutil.copy2(work_qgz, dst_qgz)

            report = {
                "qgis_project": str(dst_qgz.relative_to(project_root)).replace("\\", "/"),
                "project_crs": "EPSG:3857",
                "storage_crs": "EPSG:4326",
                "relative_paths": True,
                "osm_basemap_added": bool(osm_layer.isValid()),
                "qgis_geos_validity": validity_summary,
            }
            report_path.write_text(
                json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
            print(json.dumps(report, ensure_ascii=False, indent=2))
            return 0
        finally:
            qgs.exitQgis()


if __name__ == "__main__":
    raise SystemExit(main())
