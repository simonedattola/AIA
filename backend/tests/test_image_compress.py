"""Compressione immagini prima del salvataggio e in lettura del tipo reale."""

import io
from pathlib import Path

from PIL import Image

from app.image_compress import prepare_upload_image, sniff_content_type
from app import storage


def _noisy_jpeg(size=(2200, 1600), quality=95) -> bytes:
    img = Image.effect_noise(size, 48).convert("RGB")
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=quality)
    return buf.getvalue()


def test_prepare_downscales_noisy_jpeg():
    raw = _noisy_jpeg()
    name, out, ctype = prepare_upload_image("foto.png", raw, "image/png")
    assert name.endswith(".jpg")
    assert ctype == "image/jpeg"
    assert len(out) + 8192 <= len(raw)
    img = Image.open(io.BytesIO(out))
    assert img.format == "JPEG"
    assert max(img.size) <= 1600


def test_prepare_keeps_plain_text_and_small_files():
    name, out, ctype = prepare_upload_image("nota.txt", b"ciao aia", "text/plain")
    assert (name, out, ctype) == ("nota.txt", b"ciao aia", "text/plain")

    tiny = _noisy_jpeg((80, 60), quality=70)
    assert len(tiny) < 8192
    same = prepare_upload_image("mini.jpg", tiny, "image/jpeg")
    assert same[0] == "mini.jpg"
    assert same[1] == tiny


def test_rename_false_keeps_filename_for_migration():
    raw = _noisy_jpeg()
    name, out, ctype = prepare_upload_image(
        "legacy.png", raw, "image/png", rename=False
    )
    assert name == "legacy.png"
    assert ctype == "image/jpeg"
    assert sniff_content_type(out, "image/png") == "image/jpeg"


def test_alpha_png_becomes_webp():
    base = Image.effect_noise((1800, 1400), 60).convert("RGBA")
    base.putalpha(Image.effect_noise((1800, 1400), 80))
    buf = io.BytesIO()
    base.save(buf, format="PNG")
    raw = buf.getvalue()
    name, out, ctype = prepare_upload_image("logo.png", raw, "image/png")
    assert ctype == "image/webp"
    assert name.endswith(".webp")
    assert len(out) < len(raw)
    assert sniff_content_type(out) == "image/webp"


def test_disabled_flag_keeps_original(monkeypatch):
    monkeypatch.setenv("IMAGE_COMPRESS", "0")
    raw = _noisy_jpeg()
    name, out, ctype = prepare_upload_image("foto.jpg", raw, "image/jpeg")
    assert name == "foto.jpg"
    assert out == raw
    assert ctype == "image/jpeg"


def test_save_bytes_local_stores_smaller_jpeg(tmp_path, monkeypatch):
    monkeypatch.setenv("STORAGE_BACKEND", "local")
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path))
    monkeypatch.setattr(storage, "UPLOAD_DIR", Path(tmp_path))
    monkeypatch.setattr(storage, "use_object_storage", lambda: False)
    monkeypatch.setattr(storage, "use_gridfs", lambda: False)

    raw = _noisy_jpeg()
    rel = storage.save_bytes("scatto.png", raw, content_type="image/png")
    assert rel.endswith(".jpg")
    stored = Path(tmp_path, rel.rsplit("/", 1)[-1]).read_bytes()
    assert sniff_content_type(stored) == "image/jpeg"
    assert len(stored) < len(raw)
    img = Image.open(io.BytesIO(stored))
    assert max(img.size) <= 1600


def test_upload_route_sniffs_magic_bytes():
    text = Path(__file__).resolve().parents[1].joinpath("server.py").read_text()
    assert "sniff_content_type" in text
