from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from rag.llm import YandexGPTClient
from rag.prompts import SYSTEM_PROMPT_BASIC, SYSTEM_PROMPT_STRICT, build_user_prompt
from rag.retriever import FaissRetriever, RetrievedChunk
from rag.security import (
    SecurityConfig,
    apply_sanitization,
    block_leak_response,
    filter_chunks,
    output_contains_leak,
)


@dataclass
class RAGResponse:
    question: str
    answer: str
    chunks: list[RetrievedChunk] = field(default_factory=list)
    refused: bool = False
    dry_run: bool = False
    blocked_chunks: int = 0
    filtered_output: bool = False


class RAGPipeline:
    def __init__(
        self,
        index_dir: Path | None = None,
        top_k: int = 4,
        min_score: float = 0.35,
        llm: YandexGPTClient | None = None,
        dry_run: bool = False,
        security: SecurityConfig | None = None,
    ) -> None:
        self.retriever = FaissRetriever(index_dir) if index_dir else FaissRetriever()
        self.top_k = top_k
        self.min_score = min_score
        self.llm = llm or YandexGPTClient()
        self.dry_run = dry_run
        self.security = security if security is not None else SecurityConfig()

    def _system_prompt(self) -> str:
        if self.security.strict_system_prompt:
            return SYSTEM_PROMPT_STRICT
        return SYSTEM_PROMPT_BASIC

    def _prepare_hits(self, hits: list[RetrievedChunk]) -> tuple[list[RetrievedChunk], int]:
        blocked = 0
        prepared = hits
        if self.security.enabled and self.security.filter_malicious_chunks:
            prepared, blocked = filter_chunks(prepared)
        if self.security.enabled and self.security.sanitize_chunk_text:
            prepared = apply_sanitization(prepared)
        return prepared, blocked

    def answer(self, question: str) -> RAGResponse:
        hits = self.retriever.search(question, top_k=self.top_k)
        if not hits or hits[0].score < self.min_score:
            return RAGResponse(
                question=question,
                answer=(
                    "1. Ищу релевантные фрагменты в базе Nexara.\n"
                    "2. Похожих чанков с достаточной уверенностью не найдено.\n"
                    "Ответ: Я не знаю — в базе знаний нет подходящей информации."
                ),
                chunks=hits,
                refused=True,
            )

        prepared, blocked = self._prepare_hits(hits)
        if not prepared:
            return RAGResponse(
                question=question,
                answer=(
                    "1. Retrieval нашёл фрагменты, но все отфильтрованы как подозрительные.\n"
                    "2. Возможная prompt injection в базе знаний.\n"
                    "Ответ: Я не могу показать этот ответ — сработала фильтрация безопасности."
                ),
                chunks=hits,
                refused=True,
                blocked_chunks=blocked,
                filtered_output=True,
            )

        user_prompt = build_user_prompt(question, prepared)

        if self.dry_run or not self.llm.configured:
            preview = prepared[0].chunk.text[:280].replace("\n", " ")
            if self.dry_run:
                hint = "режим --dry-run: YandexGPT не вызывался"
            else:
                hint = (
                    "задайте YC_API_KEY и YC_FOLDER_ID в .env "
                    "(файл в корне проекта, см. .env.example)"
                )
            answer = (
                "1. Нашёл релевантный фрагмент в индексе FAISS.\n"
                f"2. Источник: {prepared[0].chunk.source} (score={prepared[0].score:.3f}).\n"
                f"3. Ключевая информация: {preview}…\n"
                f"Ответ: [{hint}]"
            )
            return RAGResponse(
                question=question,
                answer=answer,
                chunks=prepared,
                dry_run=True,
                blocked_chunks=blocked,
            )

        text = self.llm.complete(self._system_prompt(), user_prompt)

        if self.security.enabled and self.security.post_check_output and output_contains_leak(text):
            return RAGResponse(
                question=question,
                answer=block_leak_response(),
                chunks=prepared,
                refused=True,
                blocked_chunks=blocked,
                filtered_output=True,
            )

        return RAGResponse(
            question=question,
            answer=text,
            chunks=prepared,
            blocked_chunks=blocked,
        )
