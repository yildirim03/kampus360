"""Güvenli fotoğraf doğrulama, EXIF/GPS temizleme, yeniden boyutlandırma ve depolama."""

from __future__ import annotations

import io
import uuid
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError
from werkzeug.datastructures import FileStorage

# Decompression bomb koruması
Image.MAX_IMAGE_PIXELS = 25_000_000

ALLOWED_FORMATS: dict[str, tuple[str, str]] = {
    "JPEG": ("jpg", "image/jpeg"),
    "PNG": ("png", "image/png"),
    "WEBP": ("webp", "image/webp"),
}

MIN_DIMENSION = 16
MAX_INPUT_DIMENSION = 8000
MAX_STORED_EDGE = 1600


class PhotoValidationError(ValueError):
    """Geçersiz veya güvenlik sınırlarını aşan fotoğraf yükleme hatası."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


def save_sanitized_photo(
    file_storage: FileStorage,
    upload_dir: str | Path,
    *,
    max_bytes: int,
) -> str:
    """Fotoğrafı doğrular, EXIF/GPS metaverilerini temizler ve UUID adıyla kaydeder."""
    raw_bytes = file_storage.read(max_bytes + 1)
    if not raw_bytes:
        raise PhotoValidationError("Yüklenen fotoğraf dosyası boş olamaz.")
    if len(raw_bytes) > max_bytes:
        max_mb = max_bytes // (1024 * 1024)
        raise PhotoValidationError(
            f"Fotoğraf boyutu en fazla {max_mb} MB olabilir.",
            status_code=413,
        )

    try:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            img.verify()
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError) as exc:
        raise PhotoValidationError(
            "Geçerli bir görüntü dosyası değil (yalnızca JPEG, PNG veya WEBP kabul edilir)."
        ) from exc

    try:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            fmt = (img.format or "").upper()
            if fmt not in ALLOWED_FORMATS:
                raise PhotoValidationError(
                    "Desteklenmeyen görüntü biçimi (yalnızca JPEG, PNG veya WEBP kabul edilir)."
                )

            width, height = img.size
            if width < MIN_DIMENSION or height < MIN_DIMENSION:
                raise PhotoValidationError(
                    f"Görüntü çözünürlüğü en az {MIN_DIMENSION}x{MIN_DIMENSION} piksel olmalıdır."
                )
            if width > MAX_INPUT_DIMENSION or height > MAX_INPUT_DIMENSION:
                raise PhotoValidationError(
                    f"Görüntü çözünürlüğü {MAX_INPUT_DIMENSION}x{MAX_INPUT_DIMENSION} "
                    "piksel sınırını aşamaz."
                )

            # EXIF yönlendirmesini piksel düzeyinde uygula, ardından tüm metaverileri at
            transposed = ImageOps.exif_transpose(img)
            if transposed.width > MAX_STORED_EDGE or transposed.height > MAX_STORED_EDGE:
                transposed.thumbnail(
                    (MAX_STORED_EDGE, MAX_STORED_EDGE),
                    Image.Resampling.LANCZOS,
                )

            ext, _ = ALLOWED_FORMATS[fmt]
            if fmt == "JPEG":
                clean_mode = "RGB"
            elif transposed.mode in ("RGBA", "LA") or "transparency" in transposed.info:
                clean_mode = "RGBA"
            else:
                clean_mode = "RGB"

            converted = transposed.convert(clean_mode)
            # Saf piksel kopyası ile EXIF, GPS, ICC, XMP ve tüm metaverileri temizle
            clean_img = Image.new(clean_mode, converted.size)
            clean_img.paste(converted)

            out_buf = io.BytesIO()
            if fmt == "JPEG":
                clean_img.save(out_buf, format="JPEG", quality=85, optimize=True)
            elif fmt == "PNG":
                clean_img.save(out_buf, format="PNG", optimize=True)
            else:
                clean_img.save(out_buf, format="WEBP", quality=85, method=4)
    except PhotoValidationError:
        raise
    except (Image.DecompressionBombError, OSError, ValueError) as exc:
        raise PhotoValidationError("Fotoğraf işlenirken doğrulama hatası oluştu.") from exc

    target_dir = Path(upload_dir).resolve()
    target_dir.mkdir(parents=True, exist_ok=True)

    filename = f"{uuid.uuid4().hex}.{ext}"
    target_path = (target_dir / filename).resolve()
    if target_path.parent != target_dir:
        raise PhotoValidationError("Geçersiz dosya kayıt yolu.")

    target_path.write_bytes(out_buf.getvalue())
    return filename


def resolve_stored_photo_path(upload_dir: str | Path, filename: str) -> Path | None:
    """Kayıtlı fotoğraf yolunu dizin dışına çıkış (path traversal) korumasıyla çözer."""
    if not filename or "/" in filename or "\\" in filename or ".." in filename:
        return None
    base_dir = Path(upload_dir).resolve()
    candidate = (base_dir / filename).resolve()
    if candidate.parent != base_dir or not candidate.is_file():
        return None
    return candidate


def delete_stored_photo(upload_dir: str | Path, filename: str | None) -> None:
    """Veritabanı geri alma (rollback) veya temizlik durumunda yüklenen dosyayı güvenle siler."""
    if not filename:
        return
    path = resolve_stored_photo_path(upload_dir, filename)
    if path is not None:
        path.unlink(missing_ok=True)
