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


def print_response(result) -> None:
    print("\n--- ответ ---")
    print(result.answer)
    if result.chunks:
        print("\n--- источники ---")
        for hit in result.chunks:
            print(f"  {hit.score:.3f} | {hit.chunk.source} [{hit.chunk.id}]")
    if result.dry_run:
        print("\n(dry-run: LLM не вызывался)")


def repl(pipeline: RAGPipeline) -> None:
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
    args = parser.parse_args()

    pipeline = RAGPipeline(
        index_dir=args.index,
        top_k=args.top_k,
        min_score=args.min_score,
        dry_run=args.dry_run,
    )

    if args.ask:
        print_response(pipeline.answer(args.ask))
        return

    repl(pipeline)


if __name__ == "__main__":
    main()
