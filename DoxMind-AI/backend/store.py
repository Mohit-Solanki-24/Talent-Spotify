"""Embeddings and persistent Chroma storage."""
import hashlib
import os
import re
from functools import lru_cache
from pathlib import Path

import chromadb
from chromadb.config import Settings

from . import config, ingest


BATCH = 1000  # Chroma rejects very large single writes


@lru_cache
def model():
    if os.getenv("DOXMIND_EMBEDDER") == "onnx":
        from chromadb.utils.embedding_functions.onnx_mini_lm_l6_v2 import ONNXMiniLM_L6_V2
        return ONNXMiniLM_L6_V2()
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(config.EMBEDDING_MODEL)


@lru_cache
def collection():
    client = chromadb.PersistentClient(path=config.CHROMA_DIR,
                                       settings=Settings(anonymized_telemetry=False))
    return client.get_or_create_collection("documents", metadata={"hnsw:space": "cosine"},
                                           embedding_function=None)


def embed(texts: list[str]) -> list[list[float]]:
    if os.getenv("DOXMIND_EMBEDDER") == "onnx":
        # Chroma's built-in MiniLM returns normalized vectors. Limit peak RAM.
        return [v.tolist() for i in range(0, len(texts), 2)
                for v in model()(texts[i:i + 2])]
    return model().encode(texts, normalize_embeddings=True).tolist()


def delete_ids(col, ids: list[str]) -> None:
    for i in range(0, len(ids), BATCH):
        col.delete(ids=ids[i:i + BATCH])


def add_document(filename: str, data: bytes) -> dict:
    """Same content is skipped; same name with new content replaces the old chunks."""
    col = collection()
    file_hash = hashlib.sha256(data).hexdigest()
    ext = Path(filename).suffix.lower()
    if ext not in (".pdf", ".txt"):
        raise ingest.IngestError("Unsupported file type. Upload PDF or TXT only.")

    same = col.get(where={"file_hash": file_hash}, include=["metadatas"])
    if same["ids"]:
        existing = same["metadatas"][0]["filename"]
        return {"filename": filename, "status": "duplicate", "chunks": len(same["ids"]),
                "message": f"Already uploaded as {existing}. Skipped."}

    chunks = ingest.parse(filename, data)
    texts = [text for _, text in chunks]
    vectors = embed(texts)
    old_ids = col.get(where={"filename": filename}, include=[])["ids"]
    ids = [f"{file_hash}:{i}" for i in range(len(chunks))]
    metadatas = [{"filename": filename, "file_hash": file_hash, "type": ext[1:], **location}
                 for location, _ in chunks]
    try:
        for i in range(0, len(ids), BATCH):
            end = i + BATCH
            col.add(ids=ids[i:end], documents=texts[i:end], embeddings=vectors[i:end],
                    metadatas=metadatas[i:end])
    except Exception:
        # A half-saved file would later be skipped as a "duplicate", so remove it.
        delete_ids(col, ids)
        raise
    delete_ids(col, old_ids)
    return {"filename": filename, "status": "replaced" if old_ids else "added",
            "chunks": len(chunks), "message": "Processed successfully."}


def remove_document(filename: str) -> bool:
    col = collection()
    ids = col.get(where={"filename": filename}, include=[])["ids"]
    delete_ids(col, ids)
    return bool(ids)


def list_documents() -> list[dict]:
    docs: dict[str, dict] = {}
    for meta in collection().get(include=["metadatas"])["metadatas"]:
        doc = docs.setdefault(meta["filename"], {"filename": meta["filename"],
                                                 "type": meta["type"], "chunks": 0})
        doc["chunks"] += 1
    return sorted(docs.values(), key=lambda d: d["filename"].lower())


def terms(text: str) -> list[str]:
    aliases = {"xii": "12th", "x": "10th", "twelfth": "12th", "tenth": "10th",
               "%": "percentage", "percent": "percentage"}
    words = re.findall(r"[^\W_]+|%", text.casefold())
    return [aliases.get(w, w) for w in words
            if w not in {"what", "are", "is", "of", "the", "a", "an", "in", "and", "explain"}]


def search(query: str) -> list[dict]:
    """Reserve space for exact headings and field labels alongside semantic hits."""
    col = collection()
    count = col.count()
    if not count:
        return []
    dense = col.query(query_embeddings=embed([query]), n_results=min(config.TOP_K, count),
                      include=["documents", "metadatas"])
    hits = {key: {"text": text, **meta} for key, text, meta in zip(
        dense["ids"][0], dense["documents"][0], dense["metadatas"][0])}
    words = terms(query)
    if not words:
        return list(hits.values())
    phrase = " ".join(words)
    wanted = set(words)
    ranked = []
    for offset in range(0, count, 500):
        batch = col.get(limit=500, offset=offset, include=["documents", "metadatas"])
        for key, text, meta in zip(batch["ids"], batch["documents"], batch["metadatas"]):
            tokens = terms(text)
            overlap = len(wanted.intersection(tokens))
            if not overlap:
                continue
            normalized = " " + " ".join(tokens) + " "
            exact = f" {phrase} " in normalized
            definition = exact and bool(re.search(
                re.escape(phrase) + r" (?:definition|refers|means|lifecycle|process|cycle)\b", normalized))
            score = overlap / len(wanted) + exact + definition
            ranked.append((score, key, text, meta))
    merged = {}
    for _, key, text, meta in sorted(ranked, key=lambda row: -row[0])[:config.TOP_K // 2]:
        merged[key] = {"text": text, **meta}
    merged.update(hits)
    return list(merged.values())[:config.TOP_K]
