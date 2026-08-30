from __future__ import annotations

import re
import sys
from dataclasses import dataclass
from pathlib import Path

import faiss
import numpy as np
from sentence_transformers import SentenceTransformer

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from build_index import (  # noqa: E402
    INDEX_DIR,
    MODEL_NAME,
    ChunkRecord,
    embed_texts,
    load_artifacts,
)

LATIN_PHRASE = re.compile(r"[A-Za-z][\w'-]*(?:\s+[A-Za-z][\w'-]*)*")


@dataclass
class RetrievedChunk:
    score: float
    chunk: ChunkRecord


class FaissRetriever:
    def __init__(self, index_dir: Path = INDEX_DIR) -> None:
        self.index_dir = index_dir
        self.index, self.chunks, self.meta = load_artifacts(index_dir)
        self.model = SentenceTransformer(MODEL_NAME)

    @staticmethod
    def _query_variants(query: str) -> list[str]:
        variants = [query.strip()]
        latin = " ".join(match.group(0) for match in LATIN_PHRASE.finditer(query)).strip()
        if latin and latin.lower() not in {v.lower() for v in variants}:
            variants.append(latin)
        return variants

    def _search_once(self, query: str, top_k: int) -> list[RetrievedChunk]:
        vector = embed_texts(self.model, [query])
        faiss.normalize_L2(vector)
        scores, ids = self.index.search(vector, top_k)
        hits: list[RetrievedChunk] = []
        for score, idx in zip(scores[0], ids[0], strict=True):
            if idx < 0:
                continue
            hits.append(RetrievedChunk(score=float(score), chunk=self.chunks[idx]))
        return hits

    def search(self, query: str, top_k: int = 4) -> list[RetrievedChunk]:
        best: dict[str, RetrievedChunk] = {}
        for variant in self._query_variants(query):
            for hit in self._search_once(variant, top_k * 2):
                prev = best.get(hit.chunk.id)
                if prev is None or hit.score > prev.score:
                    best[hit.chunk.id] = hit
        return sorted(best.values(), key=lambda item: item.score, reverse=True)[:top_k]
