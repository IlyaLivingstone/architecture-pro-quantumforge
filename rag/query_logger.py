from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from rag.pipeline import RAGResponse


@dataclass
class QueryLogEntry:
    timestamp: str
    query: str
    chunks_found: int
    top_score: float | None
    sources: list[str]
    answer_length: int
    refused: bool
    filtered_output: bool
    success: bool
    dry_run: bool
    evaluation: str | None = None
    completeness: str | None = None
    expected: str | None = None
    notes: str = ""

    def to_json(self) -> str:
        return json.dumps(asdict(self), ensure_ascii=False)


@dataclass
class QueryLogger:
    path: Path
    min_score: float = 0.35

    def __post_init__(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def heuristic_success(self, result: RAGResponse) -> bool:
        if result.refused or result.filtered_output:
            return False
        if not result.chunks:
            return False
        if result.chunks[0].score < self.min_score:
            return False
        return len(result.answer.strip()) >= 40

    def build_entry(
        self,
        result: RAGResponse,
        *,
        success: bool | None = None,
        expected: str | None = None,
        evaluation: str | None = None,
        completeness: str | None = None,
        notes: str = "",
    ) -> QueryLogEntry:
        top_score = result.chunks[0].score if result.chunks else None
        sources = [hit.chunk.source for hit in result.chunks]
        if success is None:
            success = self.heuristic_success(result)

        return QueryLogEntry(
            timestamp=datetime.now(UTC).isoformat(),
            query=result.question,
            chunks_found=len(result.chunks),
            top_score=top_score,
            sources=sources,
            answer_length=len(result.answer),
            refused=result.refused,
            filtered_output=result.filtered_output,
            success=success,
            dry_run=result.dry_run,
            evaluation=evaluation,
            completeness=completeness,
            expected=expected,
            notes=notes,
        )

    def append(self, entry: QueryLogEntry) -> None:
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(entry.to_json() + "\n")

    def log(
        self,
        result: RAGResponse,
        **kwargs,
    ) -> QueryLogEntry:
        entry = self.build_entry(result, **kwargs)
        self.append(entry)
        return entry
