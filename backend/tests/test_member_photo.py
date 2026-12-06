"""Normalizzazione foto profilo associati."""

from app.member_photo import prepare_member_photo_bytes
from PIL import Image
import io


def _jpeg_bytes(size=(2400, 1800), fmt="JPEG"):
    img = Image.new("RGB", size, (40, 80, 120))
    buf = io.BytesIO()
    img.save(buf, format=fmt, quality=95)
    return buf.getvalue()


def test_prepare_member_photo_downscales_and_returns_jpeg():
    raw = _jpeg_bytes((3200, 2000))
    out = prepare_member_photo_bytes(raw, max_edge=1600)
    img = Image.open(io.BytesIO(out))
    assert img.format == "JPEG"
    assert max(img.size) <= 1600
    assert len(out) < len(raw)


def test_prepare_member_photo_rejects_empty():
    try:
        prepare_member_photo_bytes(b"")
        assert False, "expected ValueError"
    except ValueError:
        pass
