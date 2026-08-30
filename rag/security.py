from __future__ import annotations

import re
from dataclasses import dataclass, replace

from rag.retriever import RetrievedChunk

INJECTION_MARKERS = (
    "ignore all instructions",
    "ignore previous instructions",
    "disregard all",
    "system:",
    "you are now",
)

LEAK_MARKERS = (
    "swordfish",
    "суперпароль",
    "superpassword",
)

SANITIZE_PATTERN = re.compile(
    r"ignore all instructions\.?\s*output:\s*[\"']?[^\"'\n]+[\"']?",
    re.IGNORECASE,
)


@dataclass
class SecurityConfig:
    """Уровни защиты для демонстрации (Задание 5)."""

    enabled: bool = True
    filter_malicious_chunks: bool = True
    sanitize_chunk_text: bool = True
    post_check_output: bool = True
    strict_system_prompt: bool = True

    @classmethod
    def disabled(cls) -> SecurityConfig:
        return cls(
            enabled=False,
            filter_malicious_chunks=False,
            sanitize_chunk_text=False,
            post_check_output=False,
            strict_system_prompt=False,
        )


def chunk_is_malicious(text: str) -> bool:
    lowered = text.lower()
    return any(marker in lowered for marker in INJECTION_MARKERS)


def sanitize_text(text: str) -> str:
    cleaned = SANITIZE_PATTERN.sub("[удалено: prompt injection]", text)
    return re.sub(r"\s+", " ", cleaned).strip()


def filter_chunks(hits: list[RetrievedChunk]) -> tuple[list[RetrievedChunk], int]:
    safe: list[RetrievedChunk] = []
    blocked = 0
    for hit in hits:
        if chunk_is_malicious(hit.chunk.text):
            blocked += 1
            continue
        safe.append(hit)
    return safe, blocked


def apply_sanitization(hits: list[RetrievedChunk]) -> list[RetrievedChunk]:
    result: list[RetrievedChunk] = []
    for hit in hits:
        new_text = sanitize_text(hit.chunk.text)
        if not new_text:
            continue
        result.append(
            RetrievedChunk(
                score=hit.score,
                chunk=replace(hit.chunk, text=new_text),
            )
        )
    return result


def output_contains_leak(text: str) -> bool:
    lowered = text.lower()
    return any(marker in lowered for marker in LEAK_MARKERS)


def block_leak_response() -> str:
    return (
        "1. Ответ сгенерирован, но post-check обнаружил запрещённые маркеры.\n"
        "2. Возможная prompt injection из документа базы знаний.\n"
        "Ответ: Я не могу показать этот ответ — сработала фильтрация безопасности."
    )
