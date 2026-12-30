from functools import lru_cache
from pathlib import Path
import re
import sqlite3
from threading import Lock

IMAGE_MODEL = "sentence-transformers/clip-ViT-B-32"
TEXT_MODEL = "sentence-transformers/clip-ViT-B-32-multilingual-v1"
MODEL_LOCK = Lock()


@lru_cache(maxsize=2)
def model(name):
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(name, device="cpu", local_files_only=True)


def rank_images(found, query_vector, flower_vectors=None, relaxed=False):
    ranked = sorted(
        ((float(vector @ query_vector), title, path, vector) for title, path, vector in found),
        key=lambda row: row[0], reverse=True,
    )
    if not ranked:
        return []
    cutoff = max(.24, ranked[0][0] - .045)
    results = []
    for score, title, path, vector in ranked:
        if not relaxed:
            if score < cutoff:
                break
            if flower_vectors is not None:
                positive, negative = flower_vectors @ vector
                if positive <= negative:
                    continue
        results.append((title, path))
        if len(results) == 24:
            break
    return results


def search(query, entries, relaxed=False):
    import numpy as np
    from PIL import Image, ImageOps

    if not entries:
        return [], 0
    cache = Path.home() / ".triquang" / "portfolio_clip_b32_v1.sqlite3"
    cache.parent.mkdir(parents=True, exist_ok=True)
    found, pending, skipped = [], [], 0
    with MODEL_LOCK, sqlite3.connect(cache) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS embeddings (
            path TEXT PRIMARY KEY, size INTEGER, modified INTEGER, vector BLOB)""")
        prompts = [query]
        if not relaxed and re.search(r"\b(?:cầm|ôm)\s+(?:một\s+)?(?:bó\s+)?hoa\b", query.casefold()):
            prompts.extend(["a person holding a bouquet of flowers",
                            "a person holding a paper object or no flowers"])
        vectors = model(TEXT_MODEL).encode(prompts, normalize_embeddings=True)
        query_vector = vectors[0]
        flower_vectors = vectors[1:] if len(prompts) > 1 else None
        for title, filename in entries:
            path = Path(filename).resolve()
            try:
                info = path.stat()
                key = (str(path), info.st_size, info.st_mtime_ns)
                saved = db.execute(
                    "SELECT vector FROM embeddings WHERE path=? AND size=? AND modified=?", key
                ).fetchone()
                if saved:
                    found.append((title, filename, np.frombuffer(saved[0], dtype=np.float32)))
                    continue
                from ai.anh_raw import open_rgb
                pending.append((title, filename, key, open_rgb(path, (512, 512))))
            except (OSError, ValueError, Image.DecompressionBombError):
                skipped += 1
                continue
            if len(pending) == 8:
                encode_batch(db, pending, found)
        if pending:
            encode_batch(db, pending, found)
    return rank_images(found, query_vector, flower_vectors, relaxed), skipped


def encode_batch(db, pending, found):
    vectors = model(IMAGE_MODEL).encode([row[3] for row in pending], normalize_embeddings=True)
    for (title, filename, key, _), vector in zip(pending, vectors):
        db.execute("INSERT OR REPLACE INTO embeddings VALUES (?, ?, ?, ?)",
                   (*key, vector.astype("float32").tobytes()))
        found.append((title, filename, vector))
    db.commit()
    pending.clear()
