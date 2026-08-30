#!/usr/bin/env python3.12
"""Чанкинг базы знаний, эмбеддинги MiniLM и FAISS IndexFlatIP."""

from __future__ import annotations

import argparse
import json
import re
import time
from dataclasses import asdict, dataclass
from pathlib import Path

import faiss
import numpy as np
import tiktoken
from sentence_transformers import SentenceTransformer

ROOT = Path(__file__).resolve().parents[1]
KB_DIR = ROOT / "knowledge_base"
INDEX_DIR = ROOT / "index"

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
MODEL_URL = "https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2"
EMBED_DIM = 384

MAX_WORDS = 250
MAX_TOKENS = 256
OVERLAP_TOKENS = 32
ENCODING = "cl100k_base"
BATCH_SIZE = 32


@dataclass
class ChunkRecord:
    id: str
    text: str
    source: str
    title: str
    chunk_index: int


def get_encoder() -> tiktoken.Encoding:
    return tiktoken.get_encoding(ENCODING)


def chunk_by_tokens(text: str, enc: tiktoken.Encoding) -> list[str]:
    tokens = enc.encode(text)
    if not tokens:
        return []

    chunks: list[str] = []
    start = 0
    while start < len(tokens):
        end = min(start + MAX_TOKENS, len(tokens))
        piece = enc.decode(tokens[start:end]).strip()
        if piece:
            chunks.append(piece)
        if end >= len(tokens):
            break
        start = max(end - OVERLAP_TOKENS, start + 1)
    return chunks


def parse_markdown(path: Path) -> tuple[str, str]:
    raw = path.read_text(encoding="utf-8")
    lines = raw.splitlines()
    if lines and lines[0].startswith("# "):
        title = lines[0][2:].strip()
        body = "\n".join(lines[1:]).strip()
    else:
        title = path.stem.replace("_", " ").title()
        body = raw.strip()
    return title, body


def chunk_document(path: Path, enc: tiktoken.Encoding) -> list[ChunkRecord]:
    title, body = parse_markdown(path)
    rel_source = str(path.relative_to(ROOT))
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", body) if p.strip()]

    pieces: list[str] = []
    buffer: list[str] = []
    buffer_words = 0

    def flush_buffer() -> None:
        nonlocal buffer, buffer_words
        if buffer:
            pieces.append("\n\n".join(buffer))
            buffer = []
            buffer_words = 0

    for para in paragraphs:
        word_count = len(para.split())
        if word_count > MAX_WORDS:
            flush_buffer()
            pieces.extend(chunk_by_tokens(para, enc))
            continue

        if buffer_words + word_count > MAX_WORDS and buffer:
            pieces.append("\n\n".join(buffer))
            buffer = [buffer[-1]]
            buffer_words = len(buffer[0].split())

        buffer.append(para)
        buffer_words += word_count

    flush_buffer()

    stem = path.stem
    records: list[ChunkRecord] = []
    for idx, text in enumerate(pieces):
        records.append(
            ChunkRecord(
                id=f"{stem}-{idx:03d}",
                text=text,
                source=rel_source,
                title=title,
                chunk_index=idx,
            )
        )
    return records


def load_chunks(kb_dir: Path) -> list[ChunkRecord]:
    enc = get_encoder()
    records: list[ChunkRecord] = []
    for path in sorted(kb_dir.glob("*.md")):
        records.extend(chunk_document(path, enc))
    return records


def embed_texts(model: SentenceTransformer, texts: list[str]) -> np.ndarray:
    vectors = model.encode(
        texts,
        batch_size=BATCH_SIZE,
        show_progress_bar=True,
        convert_to_numpy=True,
        normalize_embeddings=False,
    )
    return np.asarray(vectors, dtype="float32")


def build_faiss_index(vectors: np.ndarray) -> faiss.IndexFlatIP:
    faiss.normalize_L2(vectors)
    index = faiss.IndexFlatIP(EMBED_DIM)
    index.add(vectors)
    return index


def save_artifacts(index: faiss.Index, chunks: list[ChunkRecord], index_dir: Path) -> None:
    index_dir.mkdir(parents=True, exist_ok=True)
    faiss.write_index(index, str(index_dir / "faiss.index"))
    payload = {
        "model": MODEL_NAME,
        "embed_dim": EMBED_DIM,
        "chunk_count": len(chunks),
        "chunks": [asdict(c) for c in chunks],
    }
    (index_dir / "chunks.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def load_artifacts(index_dir: Path) -> tuple[faiss.Index, list[ChunkRecord], dict]:
    meta = json.loads((index_dir / "chunks.json").read_text(encoding="utf-8"))
    index = faiss.read_index(str(index_dir / "faiss.index"))
    chunks = [ChunkRecord(**item) for item in meta["chunks"]]
    return index, chunks, meta


def search(
    query: str,
    index_dir: Path,
    top_k: int = 3,
    model: SentenceTransformer | None = None,
) -> list[tuple[float, ChunkRecord]]:
    index, chunks, _ = load_artifacts(index_dir)
    encoder = model or SentenceTransformer(MODEL_NAME)
    vector = embed_texts(encoder, [query])
    faiss.normalize_L2(vector)
    scores, ids = index.search(vector, top_k)
    hits: list[tuple[float, ChunkRecord]] = []
    for score, idx in zip(scores[0], ids[0], strict=True):
        if idx < 0:
            continue
        hits.append((float(score), chunks[idx]))
    return hits


def cmd_build(kb_dir: Path, index_dir: Path) -> dict:
    t0 = time.perf_counter()
    chunks = load_chunks(kb_dir)
    if not chunks:
        raise SystemExit(f"нет документов в {kb_dir}")

    t_chunk = time.perf_counter()
    model = SentenceTransformer(MODEL_NAME)
    vectors = embed_texts(model, [c.text for c in chunks])
    index = build_faiss_index(vectors)
    save_artifacts(index, chunks, index_dir)
    elapsed = time.perf_counter() - t0

    return {
        "documents": len(list(kb_dir.glob("*.md"))),
        "chunks": len(chunks),
        "chunking_sec": round(t_chunk - t0, 2),
        "total_sec": round(elapsed, 2),
        "index_dir": str(index_dir),
    }


def cmd_search(query: str, index_dir: Path, top_k: int) -> None:
    hits = search(query, index_dir, top_k=top_k)
    print(f"Запрос: {query}\n")
    for rank, (score, chunk) in enumerate(hits, start=1):
        preview = chunk.text.replace("\n", " ")
        if len(preview) > 220:
            preview = preview[:217] + "..."
        print(f"{rank}. score={score:.4f} | {chunk.source} [{chunk.id}]")
        print(f"   {preview}\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="FAISS-индекс для базы Nexara")
    sub = parser.add_subparsers(dest="command")

    build_parser = sub.add_parser("build", help="построить индекс")
    build_parser.add_argument("--kb", type=Path, default=KB_DIR)
    build_parser.add_argument("--out", type=Path, default=INDEX_DIR)

    search_parser = sub.add_parser("search", help="пример поиска по индексу")
    search_parser.add_argument("query")
    search_parser.add_argument("--k", type=int, default=3)
    search_parser.add_argument("--index", type=Path, default=INDEX_DIR)

    args = parser.parse_args()
    command = args.command or "build"

    if command == "build":
        stats = cmd_build(args.kb, args.out)
        print(
            f"готово: {stats['chunks']} чанков из {stats['documents']} файлов "
            f"за {stats['total_sec']} с -> {stats['index_dir']}"
        )
    elif command == "search":
        cmd_search(args.query, args.index, args.k)
    else:
        parser.error(f"неизвестная команда: {command}")


if __name__ == "__main__":
    main()
