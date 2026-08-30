from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from rag.llm import YandexGPTClient
from rag.prompts import SYSTEM_PROMPT, build_user_prompt
from rag.retriever import FaissRetriever, RetrievedChunk


@dataclass
class RAGResponse:
    question: str
    answer: str
    chunks: list[RetrievedChunk] = field(default_factory=list)
    refused: bool = False
    dry_run: bool = False


class RAGPipeline:
    def __init__(
        self,
        index_dir: Path | None = None,
        top_k: int = 4,
        min_score: float = 0.35,
        llm: YandexGPTClient | None = None,
        dry_run: bool = False,
    ) -> None:
        self.retriever = FaissRetriever(index_dir) if index_dir else FaissRetriever()
        self.top_k = top_k
        self.min_score = min_score
        self.llm = llm or YandexGPTClient()
        self.dry_run = dry_run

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

        user_prompt = build_user_prompt(question, hits)

        if self.dry_run or not self.llm.configured:
            preview = hits[0].chunk.text[:280].replace("\n", " ")
            if self.dry_run:
                hint = "режим --dry-run: YandexGPT не вызывался"
            else:
                hint = (
                    "задайте YC_API_KEY и YC_FOLDER_ID в .env "
                    "(файл в корне проекта, см. .env.example)"
                )
            answer = (
                "1. Нашёл релевантный фрагмент в индексе FAISS.\n"
                f"2. Источник: {hits[0].chunk.source} (score={hits[0].score:.3f}).\n"
                f"3. Ключевая информация: {preview}…\n"
                f"Ответ: [{hint}]"
            )
            return RAGResponse(
                question=question,
                answer=answer,
                chunks=hits,
                dry_run=True,
            )

        text = self.llm.complete(SYSTEM_PROMPT, user_prompt)
        return RAGResponse(question=question, answer=text, chunks=hits)
