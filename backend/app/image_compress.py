"""Ridimensiona le immagini prima di salvarle (Atlas M0, tetto 512 MB).

Foto da telefono da diversi MB diventano JPEG o WebP circa 1600 px, qualità 75.
PDF, audio, SVG e GIF animate restano invariati. Se la copia compressa non
risparmia almeno 8 KB, si tiene l'originale.
"""

from __future__ import annotations

import io
import logging
import os

from PIL import Image, ImageOps

logger = logging.getLogger(__name__)

MIN_SAVINGS_BYTES = 8_192
_RASTER_EXT = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".tif", ".tiff"}


class _Skip(Exception):
    """Immagine da non ricodificare (animata, SVG, illeggibile)."""


def image_compress_enabled() -> bool:
    flag = (os.environ.get("IMAGE_COMPRESS") or "1").strip().lower()
    return flag not in {"0", "false", "no", "off"}


def image_max_edge() -> int:
    try:
        edge = int(os.environ.get("IMAGE_MAX_EDGE") or "1600")
    except ValueError:
        edge = 1600
    return max(480, min(edge, 4096))


def image_jpeg_quality() -> int:
    try:
        quality = int(os.environ.get("IMAGE_JPEG_QUALITY") or "75")
    except ValueError:
        quality = 75
    return max(40, min(quality, 95))


def sniff_content_type(data: bytes, fallback: str | None = None) -> str:
    """Tipo reale dai magic byte, così un JPEG servito con URL .png resta visibile."""
    if len(data) >= 3 and data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if len(data) >= 8 and data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if len(data) >= 6 and data[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    if data[:5] == b"%PDF-":
        return "application/pdf"
    return fallback or "application/octet-stream"


def looks_like_raster(name: str, data: bytes, content_type: str | None) -> bool:
    ctype = (content_type or "").split(";")[0].strip().lower()
    if ctype == "image/svg+xml":
        return False
    ext = ""
    if name and "." in name:
        ext = "." + name.rsplit(".", 1)[-1].lower()
    if ext == ".svg" or data[:5].lower() == b"<?xml" or data[:4].lower() == b"<svg":
        return False
    if ctype.startswith("image/") and ctype != "image/svg+xml":
        return True
    if ext in _RASTER_EXT:
        return True
    sniffed = sniff_content_type(data, "")
    return sniffed.startswith("image/")


def _has_useful_alpha(img: Image.Image) -> bool:
    if img.mode in ("RGBA", "LA"):
        lo, hi = img.getchannel("A").getextrema()
        return lo < 255
    if img.mode == "P" and "transparency" in img.info:
        return True
    return False


def _downscale(img: Image.Image, max_edge: int) -> Image.Image:
    width, height = img.size
    longest = max(width, height)
    if longest <= max_edge:
        return img
    scale = max_edge / float(longest)
    return img.resize(
        (max(1, int(width * scale)), max(1, int(height * scale))),
        Image.Resampling.LANCZOS,
    )


def _canvas_from_bytes(data: bytes) -> tuple[Image.Image, bool]:
    img = Image.open(io.BytesIO(data))
    frames = getattr(img, "n_frames", 1) or 1
    # GIF/WebP animati: non ricodificare. MPO (foto multi-frame) usa il primo frame.
    if frames > 1 and (img.format or "").upper() in {"GIF", "WEBP"}:
        raise _Skip()
    try:
        img.seek(0)
    except EOFError:
        pass
    img = ImageOps.exif_transpose(img) or img
    keep_alpha = _has_useful_alpha(img)
    if keep_alpha:
        img = img.convert("RGBA")
    elif img.mode != "RGB":
        img = img.convert("RGB")
    return _downscale(img, image_max_edge()), keep_alpha


def _encode_for_web(
    img: Image.Image, keep_alpha: bool, quality: int
) -> tuple[bytes, str]:
    buf = io.BytesIO()
    if keep_alpha:
        img.save(buf, format="WEBP", quality=quality, method=4)
        return buf.getvalue(), "image/webp"
    img.save(buf, format="JPEG", quality=quality, optimize=True, progressive=True)
    return buf.getvalue(), "image/jpeg"


def compress_raster(data: bytes) -> tuple[bytes, str] | None:
    """Ritorna (byte, content-type) se conviene, altrimenti None.

    Non consulta IMAGE_COMPRESS: lo script di migrazione deve poter stimare
    il risparmio anche quando il flag di runtime è spento.
    """
    if not data or len(data) < MIN_SAVINGS_BYTES:
        return None
    try:
        img, keep_alpha = _canvas_from_bytes(data)
        out, out_type = _encode_for_web(img, keep_alpha, image_jpeg_quality())
    except _Skip:
        return None
    except Exception as exc:
        logger.warning("Compressione immagine saltata: %s", exc)
        return None
    if len(data) - len(out) < MIN_SAVINGS_BYTES:
        return None
    return out, out_type


def _replace_ext(name: str, ext: str) -> str:
    stem = name.rsplit(".", 1)[0] if "." in name else name
    return f"{stem}.{ext}"


def prepare_upload_image(
    name: str,
    data: bytes,
    content_type: str | None = None,
    *,
    rename: bool = True,
) -> tuple[str, bytes, str | None]:
    """Comprime se è un'immagine raster. Con rename=False il nome file non cambia."""
    if not image_compress_enabled() or not looks_like_raster(name, data, content_type):
        return name, data, content_type
    compressed = compress_raster(data)
    if compressed is None:
        return name, data, content_type
    out, out_type = compressed
    new_name = name
    if rename:
        if out_type == "image/jpeg":
            new_name = _replace_ext(name, "jpg")
        elif out_type == "image/webp":
            new_name = _replace_ext(name, "webp")
    logger.info(
        "image_compressed name=%s bytes_in=%s bytes_out=%s type=%s",
        new_name,
        len(data),
        len(out),
        out_type,
    )
    return new_name, out, out_type
