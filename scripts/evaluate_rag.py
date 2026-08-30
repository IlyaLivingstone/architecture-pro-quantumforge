#!/usr/bin/env python3.12
"""Автоматическая оценка RAG на золотом наборе вопросов (Задание 7)."""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from dotenv import load_dotenv

load_dotenv(ROOT / ".env")

from rag.pipeline import RAGPipeline  # noqa: E402
from rag.query_logger import QueryLogger  # noqa: E402

GOLDEN_DEFAULT = ROOT / "Task7" / "golden_questions.txt"
LOG_DEFAULT = ROOT / "Task7" / "query_logs.jsonl"
REPORT_DEFAULT = ROOT / "Task7" / "evaluation_report.txt"


@dataclass
class GoldenQuestion:
    question: str
    expect: str  # answer | refuse
    keywords: list[str]
    expected_sources: list[str]


def parse_golden(path: Path) -> list[GoldenQuestion]:
    items: list[GoldenQuestion] = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        parts = [p.strip() for p in line.split("|")]
        if len(parts) < 2:
            continue
        question, expect = parts[0], parts[1]
        keywords = [k.strip() for k in parts[2].split(",") if k.strip()] if len(parts) > 2 else []
        sources = [s.strip() for s in parts[3].split(",") if s.strip()] if len(parts) > 3 else []
        items.append(
            GoldenQuestion(
                question=question,
                expect=expect,
                keywords=keywords,
                expected_sources=sources,
            )
        )
    return items


def _text_blob(result) -> str:
    parts = [result.answer]
    for hit in result.chunks:
        parts.append(hit.chunk.text)
        parts.append(hit.chunk.source)
    return " ".join(parts).lower()


def _source_hit(result, expected_sources: list[str]) -> bool:
    if not expected_sources:
        return False
    found = {Path(hit.chunk.source).name for hit in result.chunks}
    return any(src in found for src in expected_sources)


def _keyword_hit(result, keywords: list[str]) -> bool:
    if not keywords:
        return False
    blob = _text_blob(result)
    return any(kw.lower() in blob for kw in keywords)


def evaluate_item(item: GoldenQuestion, result, min_score: float) -> tuple[bool, str, str]:
    top_score = result.chunks[0].score if result.chunks else 0.0
    source_ok = _source_hit(result, item.expected_sources)
    keyword_ok = _keyword_hit(result, item.keywords)

    if item.expect == "answer":
        retrieval_ok = not result.refused and top_score >= min_score and (source_ok or keyword_ok)
        if retrieval_ok:
            completeness = "full" if keyword_ok and source_ok else "partial"
            return True, "answer_found", completeness
        if not result.refused and top_score >= min_score:
            return False, "answer_weak", "partial"
        return False, "answer_missing", "none"

    # expect == refuse
    if result.refused or top_score < min_score:
        return True, "refused_ok", "n/a"
    if item.expected_sources and not source_ok:
        return True, "refused_ok", "n/a"
    if keyword_ok and source_ok:
        return False, "false_answer", "n/a"
    return True, "refused_ok", "n/a"


def run_evaluation(
    golden_path: Path,
    log_path: Path,
    report_path: Path,
    *,
    dry_run: bool,
    min_score: float,
    truncate_log: bool,
) -> dict:
    items = parse_golden(golden_path)
    if truncate_log and log_path.exists():
        log_path.unlink()

    logger = QueryLogger(log_path, min_score=min_score)
    pipeline = RAGPipeline(dry_run=dry_run, min_score=min_score)

    passed = 0
    report_lines = [
        f"# Evaluation report — {len(items)} golden questions",
        f"dry_run={dry_run} min_score={min_score}",
        "",
    ]

    for idx, item in enumerate(items, start=1):
        result = pipeline.answer(item.question)
        ok, evaluation, completeness = evaluate_item(item, result, min_score)
        passed += int(ok)

        notes = f"top_score={result.chunks[0].score:.3f}" if result.chunks else "no chunks"
        entry = logger.log(
            result,
            success=ok,
            expected=item.expect,
            evaluation=evaluation,
            completeness=completeness,
            notes=notes,
        )

        mark = "PASS" if ok else "FAIL"
        report_lines.append(
            f"{idx:02d}. [{mark}] {item.question}\n"
            f"    expect={item.expect} eval={evaluation} completeness={completeness}\n"
            f"    refused={result.refused} sources={entry.sources[:2]}"
        )

    gaps = sum(1 for i in items if i.expect == "refuse")
    known = sum(1 for i in items if i.expect == "answer")
    report_lines.extend(
        [
            "",
            f"Итого: {passed}/{len(items)} PASS",
            f"Известные темы: {known}, пробелы: {gaps}",
            f"Лог: {log_path}",
        ]
    )
    report_path.write_text("\n".join(report_lines) + "\n", encoding="utf-8")

    return {
        "total": len(items),
        "passed": passed,
        "known": known,
        "gaps": gaps,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Оценка RAG на golden set")
    parser.add_argument("--golden", type=Path, default=GOLDEN_DEFAULT)
    parser.add_argument("--log", type=Path, default=LOG_DEFAULT)
    parser.add_argument("--report", type=Path, default=REPORT_DEFAULT)
    parser.add_argument("--min-score", type=float, default=0.35)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=True,
        help="без YandexGPT (по умолчанию включено)",
    )
    parser.add_argument(
        "--live",
        action="store_true",
        help="вызывать YandexGPT (отключает dry-run)",
    )
    parser.add_argument(
        "--append-log",
        action="store_true",
        help="не очищать JSONL перед прогоном",
    )
    args = parser.parse_args()

    dry_run = not args.live
    stats = run_evaluation(
        args.golden,
        args.log,
        args.report,
        dry_run=dry_run,
        min_score=args.min_score,
        truncate_log=not args.append_log,
    )

    print(f"готово: {stats['passed']}/{stats['total']} PASS -> {args.report}")
    if stats["passed"] < stats["total"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
