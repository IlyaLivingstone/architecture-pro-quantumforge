#!/usr/bin/env python3.12
"""Консольный RAG-бот Nexara: FAISS + YandexGPT Lite."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from dotenv import load_dotenv

load_dotenv(ROOT / ".env")

from rag.pipeline import RAGPipeline  # noqa: E402
from rag.query_logger import QueryLogger  # noqa: E402
from rag.security import SecurityConfig  # noqa: E402


def print_response(result) -> None:
    print("\n--- ответ ---")
    print(result.answer)
    if result.blocked_chunks:
        print(f"\n(отфильтровано чанков: {result.blocked_chunks})")
    if result.filtered_output:
        print("(сработала защита: post-check или chunk-filter)")
    if result.chunks:
        print("\n--- источники ---")
        for hit in result.chunks:
            print(f"  {hit.score:.3f} | {hit.chunk.source} [{hit.chunk.id}]")
    if result.dry_run:
        print("\n(dry-run: LLM не вызывался)")


def repl(pipeline: RAGPipeline, query_logger: QueryLogger | None = None) -> None:
    print("Nexara RAG-бот. Пустой ввод или 'exit' — выход.\n")
    while True:
        try:
            question = input("Вы: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nВыход.")
            break
        if not question or question.lower() in {"exit", "quit", "q"}:
            print("Выход.")
            break
        result = pipeline.answer(question)
        print_response(result)
        if query_logger:
            query_logger.log(result)


def main() -> None:
    parser = argparse.ArgumentParser(description="RAG-бот QuantumForge / Nexara")
    parser.add_argument("--ask", help="один вопрос без REPL")
    parser.add_argument("--top-k", type=int, default=4)
    parser.add_argument("--min-score", type=float, default=0.35)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="без вызова YandexGPT (проверка retrieval)",
    )
    parser.add_argument("--index", type=Path, default=None)
    parser.add_argument(
        "--unsafe",
        action="store_true",
        help="отключить фильтры безопасности (демо уязвимости, Задание 5)",
    )
    parser.add_argument(
        "--log-jsonl",
        type=Path,
        default=None,
        help="append JSONL-лог запроса (Задание 7)",
    )
    args = parser.parse_args()

    security = SecurityConfig.disabled() if args.unsafe else SecurityConfig()

    pipeline = RAGPipeline(
        index_dir=args.index,
        top_k=args.top_k,
        min_score=args.min_score,
        dry_run=args.dry_run,
        security=security,
    )

    query_logger = (
        QueryLogger(args.log_jsonl, min_score=args.min_score) if args.log_jsonl else None
    )

    if args.ask:
        result = pipeline.answer(args.ask)
        print_response(result)
        if query_logger:
            query_logger.log(result)
        return

    repl(pipeline, query_logger)


if __name__ == "__main__":
    main()
