#!/usr/bin/env python3
"""Misura lo spazio MongoDB e, solo con --apply, comprime le immagini in GridFS.

Dry-run di default: non scrive e non cancella nulla. Stampa data size e index
size per database e collection, i file GridFS (immagini, audio, orfani, versioni
vecchie) e quanti byte si libererebbero comprimendo le immagini a 1600 px,
qualità 75.

    cd backend
    python scripts/shrink_mongo_storage.py
    python scripts/shrink_mongo_storage.py --apply

--apply sostituisce il contenuto delle immagini GridFS con la copia più piccola,
tenendo lo stesso nome file. Non elimina articoli, designazioni, messaggi, file
non immagine, né file orfani. Per ogni immagine tiene una sola versione GridFS
(quella servita dal sito): le revisioni precedenti dello stesso filename vengono
tolte, altrimenti Atlas continuerebbe a contarle.

Richiede MONGO_URL (ambiente o backend/.env). Non va lanciato contro la
produzione finché il report dry-run non è stato letto. L'IP deve essere
autorizzato su Atlas.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.image_compress import compress_raster, looks_like_raster  # noqa: E402

UPLOAD_RE = re.compile(r"/api/uploads/([^\"'\s?#]+)")
SKIP_WALK = {"uploads.chunks", "uploads.files"}
# Atlas nega dbStats su questi database a un utente non admin (errore 8000).
SKIP_DB_STATS = {"local", "config"}
# Margine sotto il tetto M0 (512 MB) durante la riscrittura, un file alla volta.
APPLY_CEILING_BYTES = 500 * 1024 * 1024


def _load_dotenv(path: Path) -> None:
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def _mb(num: int | float) -> str:
    return f"{num / 1024 / 1024:.1f} MB"


def _host(mongo_url: str) -> str:
    rest = mongo_url.split("://", 1)[-1]
    if "@" in rest:
        rest = rest.rsplit("@", 1)[-1]
    return rest.split("/", 1)[0].split("?", 1)[0] or "(host sconosciuto)"


def _walk(value, refs: set[str], embedded: list[int]) -> None:
    if isinstance(value, str):
        if "data:image" in value and "base64," in value:
            for match in re.finditer(
                r"data:image/[a-zA-Z0-9.+-]+;base64,([A-Za-z0-9+/=\s]+)",
                value,
            ):
                payload = re.sub(r"\s+", "", match.group(1))
                embedded.append(int(len(payload) * 3 / 4))
        if "/api/uploads/" in value:
            for name in UPLOAD_RE.findall(value):
                refs.add(unquote(name).strip())
        return
    if isinstance(value, dict):
        for item in value.values():
            _walk(item, refs, embedded)
        return
    if isinstance(value, (list, tuple)):
        for item in value:
            _walk(item, refs, embedded)


def _coll_stats(db, name: str) -> dict:
    try:
        stats = db.command("collStats", name)
    except Exception:
        stats = None
    if stats is None:
        try:
            rows = list(db[name].aggregate([{"$collStats": {"storageStats": {}}}]))
        except Exception as exc:
            raise RuntimeError(f"statistiche non leggibili ({exc})") from exc
        storage = (rows[0].get("storageStats") if rows else None) or {}
        stats = {
            "count": storage.get("count") or 0,
            "size": storage.get("size") or 0,
            "storageSize": storage.get("storageSize") or 0,
            "totalIndexSize": storage.get("totalIndexSize") or 0,
        }
    return {
        "count": int(stats.get("count") or 0),
        "size": int(stats.get("size") or 0),
        "storageSize": int(stats.get("storageSize") or 0),
        "indexSize": int(stats.get("totalIndexSize") or 0),
    }


def _db_logical(stats: dict) -> int:
    return int(stats.get("dataSize") or 0) + int(stats.get("indexSize") or 0)


def collect_refs(db) -> tuple[set[str], int, dict[str, int]]:
    refs: set[str] = set()
    embedded_by_coll: dict[str, int] = {}
    embedded_total = 0
    try:
        names = sorted(db.list_collection_names())
    except Exception as exc:
        print(f"  Elenco collection non leggibile ({exc})")
        return refs, embedded_total, embedded_by_coll
    for name in names:
        if name.startswith("system.") or name in SKIP_WALK:
            continue
        coll_embedded: list[int] = []
        try:
            docs = db[name].find({})
        except Exception as exc:
            print(f"  {name}: documenti non leggibili ({exc})")
            continue
        try:
            for doc in docs:
                _walk(doc, refs, coll_embedded)
        except Exception as exc:
            print(f"  {name}: documenti non leggibili ({exc})")
            continue
        if coll_embedded:
            embedded_by_coll[name] = sum(coll_embedded)
            embedded_total += embedded_by_coll[name]
    return refs, embedded_total, embedded_by_coll


def _is_image_file(filename: str, content_type: str | None, length: int) -> bool:
    if length <= 0:
        return False
    return looks_like_raster(filename, b"", content_type)


def drop_other_versions(fs, name: str, keep_id) -> None:
    """Tiene un solo GridFS file per nome. Il sito legge solo l'ultima versione."""
    for doc in list(fs.find({"filename": name})):
        if doc._id != keep_id:
            fs.delete(doc._id)


def replace_gridfs_image(fs, name: str, data: bytes, content_type: str):
    """Scrive la copia nuova e poi toglie le versioni precedenti di quel filename."""
    new_id = fs.put(data, filename=name, contentType=content_type)
    drop_other_versions(fs, name, new_id)
    return new_id


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Report spazio MongoDB e compressione immagini GridFS (dry-run di default)."
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Riscrive le immagini GridFS con la copia compressa. Senza questo flag non scrive.",
    )
    args = parser.parse_args()

    _load_dotenv(ROOT / ".env")
    mongo_url = (os.environ.get("MONGO_URL") or "").strip()
    db_name = (os.environ.get("DB_NAME") or "aia_legnano").strip()
    if not mongo_url:
        print("MONGO_URL mancante. Impostalo nell'ambiente o in backend/.env.")
        return 2

    from gridfs import GridFS
    from pymongo import MongoClient

    client = MongoClient(
        mongo_url,
        serverSelectionTimeoutMS=15000,
        socketTimeoutMS=120000,
    )
    client.admin.command("ping")
    db = client[db_name]
    mode = "APPLY (scrive le immagini compresse)" if args.apply else "DRY-RUN (sola lettura)"
    print(f"Host: {_host(mongo_url)}")
    print(f"Database: {db_name}")
    print(f"Modalità: {mode}")
    print()

    print("=== Database sul cluster ===")
    cluster_logical = 0
    target_logical = 0
    try:
        database_names = sorted(client.list_database_names())
    except Exception as exc:
        print(f"  Elenco database non leggibile ({exc})")
        database_names = [db_name]
    for name in database_names:
        if name in SKIP_DB_STATS:
            print(f"  {name}: statistiche non leggibili (database di sistema)")
            continue
        try:
            stats = client[name].command("dbStats")
        except Exception as exc:
            print(f"  {name}: statistiche non leggibili ({exc})")
            continue
        logical = _db_logical(stats)
        cluster_logical += logical
        mark = "  <-- questo sito" if name == db_name else ""
        if name == db_name:
            target_logical = logical
        print(
            f"  {name}: dati {_mb(stats.get('dataSize') or 0)}, "
            f"indici {_mb(stats.get('indexSize') or 0)}, "
            f"logico {_mb(logical)}{mark}"
        )
    print(f"Somma logico (dati + indici): {_mb(cluster_logical)}")
    print()

    print(f"=== Collection in {db_name} ===")
    rows = []
    try:
        collection_names = list(db.list_collection_names())
    except Exception as exc:
        print(f"  Elenco collection non leggibile ({exc})")
        collection_names = []
    for name in collection_names:
        if name.startswith("system."):
            continue
        try:
            stats = _coll_stats(db, name)
        except Exception as exc:
            print(f"  {name}: statistiche non leggibili ({exc})")
            continue
        rows.append((stats["size"] + stats["indexSize"], name, stats))
    rows.sort(reverse=True)
    for _, name, stats in rows:
        print(
            f"  {name}: dati {_mb(stats['size'])}, indici {_mb(stats['indexSize'])}, "
            f"documenti {stats['count']}"
        )
    print()

    print("=== Riferimenti e base64 nei documenti ===")
    refs, embedded_total, embedded_by_coll = collect_refs(db)
    print(f"  Path /api/uploads/ citati: {len(refs)}")
    if embedded_total:
        print(f"  Immagini base64 dentro i documenti: circa {_mb(embedded_total)}")
        for name, size in sorted(embedded_by_coll.items(), key=lambda item: -item[1]):
            print(f"    {name}: {_mb(size)}")
        print("  Questo script non riscrive l'HTML. Segnalato solo nel report.")
    else:
        print("  Nessuna immagine data:image/base64 trovata nei documenti.")
    print()

    fs = GridFS(db, collection="uploads")
    grouped: dict[str, list[dict]] = defaultdict(list)
    try:
        file_docs = db["uploads.files"].find(
            {}, {"filename": 1, "length": 1, "uploadDate": 1, "contentType": 1}
        )
        for doc in file_docs:
            grouped[doc.get("filename") or ""].append(doc)
    except Exception as exc:
        print(f"  uploads.files non leggibile ({exc})")

    print("=== GridFS collection uploads ===")
    print(f"  File distinti: {len(grouped)}")
    total_bytes = sum(int(doc.get("length") or 0) for docs in grouped.values() for doc in docs)
    print(f"  Byte di tutte le versioni: {_mb(total_bytes)}")

    image_files = 0
    image_before = 0
    image_after = 0
    rewritten = 0
    skipped_small = 0
    older_kept = 0
    older_dropped_with_rewrite = 0
    orphan_bytes = 0
    orphan_count = 0
    other_bytes = 0
    errors = 0
    logical_estimate = target_logical

    if args.apply and target_logical > APPLY_CEILING_BYTES:
        print()
        print(
            f"APPLY interrotto: il database è già a {_mb(target_logical)}, "
            "sopra i 500 MB. Una riscrittura può superare per un attimo il tetto "
            "da 512 MB di Atlas e venire rifiutata. Liberare prima altro spazio."
        )
        client.close()
        return 1

    print()
    print("=== Compressione immagini ===")
    names = sorted(grouped)
    for index, name in enumerate(names, start=1):
        versions = sorted(
            grouped[name],
            key=lambda doc: doc.get("uploadDate") or datetime.min,
        )
        latest = versions[-1]
        latest_len = int(latest.get("length") or 0)
        older_len = sum(int(doc.get("length") or 0) for doc in versions[:-1])
        content_type = latest.get("contentType")
        referenced = name in refs
        if not referenced:
            orphan_count += 1
            orphan_bytes += latest_len + older_len

        if not _is_image_file(name, content_type, latest_len):
            other_bytes += latest_len + older_len
            older_kept += older_len
            continue

        image_files += 1
        try:
            raw = fs.get_last_version(name).read()
        except Exception as exc:
            errors += 1
            print(f"  lettura fallita {name}: {exc}")
            image_before += latest_len
            image_after += latest_len
            older_kept += older_len
            continue

        image_before += len(raw)
        compressed = compress_raster(raw)
        if compressed is None:
            skipped_small += 1
            image_after += len(raw)
            older_dropped_with_rewrite += older_len
            if args.apply and older_len:
                try:
                    drop_other_versions(fs, name, latest["_id"])
                    logical_estimate -= older_len
                except Exception as exc:
                    errors += 1
                    older_dropped_with_rewrite -= older_len
                    older_kept += older_len
                    print(f"  pulizia versioni fallita {name}: {exc}")
            continue

        out, out_type = compressed
        image_after += len(out)
        older_dropped_with_rewrite += older_len
        if args.apply:
            try:
                if logical_estimate + len(out) > APPLY_CEILING_BYTES:
                    print(
                        "  STOP: la prossima scrittura si avvicina al tetto 512 MB. "
                        "Il resto delle immagini non è stato toccato."
                    )
                    image_after += len(raw) - len(out)
                    older_dropped_with_rewrite -= older_len
                    older_kept += older_len
                    break
                replace_gridfs_image(fs, name, out, out_type)
                logical_estimate += len(out) - len(raw) - older_len
                rewritten += 1
            except Exception as exc:
                errors += 1
                print(f"  scrittura fallita {name}: {exc}")
                image_after += len(raw) - len(out)
                older_dropped_with_rewrite -= older_len
                older_kept += older_len
        if index % 25 == 0:
            print(f"  ... {index}/{len(names)} file esaminati", flush=True)

    saved_pixels = image_before - image_after
    saved_total = saved_pixels + older_dropped_with_rewrite
    print(f"  Immagini esaminate: {image_files}")
    print(f"  Già abbastanza piccole (non toccate): {skipped_small}")
    print(f"  Byte immagini attuali (ultima versione): {_mb(image_before)}")
    print(f"  Byte dopo compressione: {_mb(image_after)}")
    print(f"  Risparmio sulla ultima versione: {_mb(saved_pixels)}")
    version_label = (
        "Versioni precedenti delle immagini tolte"
        if args.apply
        else "Versioni precedenti delle immagini che --apply toglierebbe"
    )
    print(f"  {version_label}: {_mb(older_dropped_with_rewrite)}")
    print(f"  Versioni precedenti lasciate al loro posto: {_mb(older_kept)}")
    print(f"  File non immagine (audio, pdf, zip, …): {_mb(other_bytes)}")
    print(
        f"  File non citati da nessun documento: {orphan_count} "
        f"({_mb(orphan_bytes)}). Non vengono cancellati."
    )
    if errors:
        print(f"  Errori: {errors}")
    print()
    print(f"Spazio immagini liberabile con --apply: circa {_mb(max(saved_total, 0))}")
    print(
        "Il logical size Atlas scende circa di quella cifra "
        "(i file non immagine e i documenti testuali restano)."
    )
    if not args.apply:
        print("Nessuna scrittura eseguita.")
        print("Per applicare: python scripts/shrink_mongo_storage.py --apply")
    else:
        print(f"Immagini riscritte: {rewritten}")
    client.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
