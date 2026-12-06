"""Normalizza foto profilo associati (MPO/HEIC/grandi → JPEG utilizzabile sul web)."""

from __future__ import annotations

import io
import logging

from PIL import Image, ImageOps

logger = logging.getLogger(__name__)

# Lato lungo massimo: abbastanza per retina su card ~300px, evita file multi-MB.
MEMBER_PHOTO_MAX_EDGE = 1600
MEMBER_PHOTO_JPEG_QUALITY = 88


def prepare_member_photo_bytes(
    data: bytes, max_edge: int = MEMBER_PHOTO_MAX_EDGE
) -> bytes:
    """
    Converte in JPEG RGB, corregge EXIF, ridimensiona.
    I file MPO (foto 3D/multi-frame da alcune fotocamere) spesso appaiono
    sfocati o “a bassa risoluzione” nel browser: si usa solo il primo frame.
    """
    if not data:
        raise ValueError("Immagine vuota")

    img = Image.open(io.BytesIO(data))
    # MPO / multi-frame: resta sul frame primario
    try:
        img.seek(0)
    except EOFError:
        pass

    img = ImageOps.exif_transpose(img)
    if img.mode not in ("RGB", "L"):
        img = img.convert("RGB")
    elif img.mode == "L":
        img = img.convert("RGB")

    w, h = img.size
    longest = max(w, h)
    if longest > max_edge:
        scale = max_edge / float(longest)
        img = img.resize(
            (max(1, int(w * scale)), max(1, int(h * scale))),
            Image.Resampling.LANCZOS,
        )

    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=MEMBER_PHOTO_JPEG_QUALITY, optimize=True)
    out = buf.getvalue()
    logger.info(
        "member_photo_processed in_bytes=%s out_bytes=%s size=%sx%s",
        len(data),
        len(out),
        img.size[0],
        img.size[1],
    )
    return out
