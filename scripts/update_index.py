#!/usr/bin/env python3.12
"""Инкрементальное обновление базы знаний и FAISS-индекса (Задание 6).

Источник новых документов — каталог docs/incoming/ (локальный «inbox»).
Скрипт копирует новые и изменённые .md в knowledge_base/, пересобирает индекс
и пишет структурированный лог.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INCOMING_DIR = ROOT / "docs" / "incoming"
KB_DIR = ROOT / "knowledge_base"
INDEX_DIR = ROOT / "index"
MANIFEST_PATH = INDEX_DIR / "manifest.json"
DEFAULT_LOG = ROOT / "logs" / "update_index.log"

sys.path.insert(0, str(ROOT / "scripts"))
from build_index import cmd_build  # noqa: E402


@dataclass
class SyncStats:
    scanned: int = 0
    added: list[str] = field(default_factory=list)
    updated: list[str] = field(default_factory=list)
    unchanged: list[str] = field(default_factory=list)
    removed_from_kb: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


@dataclass
class UpdateReport:
    started_at: str
    finished_at: str = ""
    duration_sec: float = 0.0
    sync: SyncStats = field(default_factory=SyncStats)
    index_rebuilt: bool = False
    chunks_before: int | None = None
    chunks_after: int | None = None
    index_size_bytes: int | None = None
    status: str = "ok"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(65536), b""):
            digest.update(block)
    return digest.hexdigest()


def load_manifest(path: Path) -> dict:
    if not path.exists():
        return {"version": 1, "files": {}}
    return json.loads(path.read_text(encoding="utf-8"))


def save_manifest(path: Path, manifest: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")


def chunk_count(index_dir: Path) -> int | None:
    chunks_file = index_dir / "chunks.json"
    if not chunks_file.exists():
        return None
    meta = json.loads(chunks_file.read_text(encoding="utf-8"))
    return int(meta.get("chunk_count", len(meta.get("chunks", []))))


def index_size(index_dir: Path) -> int | None:
    faiss_file = index_dir / "faiss.index"
    if not faiss_file.exists():
        return None
    return faiss_file.stat().st_size


def sync_incoming(
    incoming_dir: Path,
    kb_dir: Path,
    manifest_path: Path,
    remove_missing: bool,
) -> SyncStats:
    stats = SyncStats()
    manifest = load_manifest(manifest_path)
    files_meta: dict = manifest.setdefault("files", {})

    incoming_dir.mkdir(parents=True, exist_ok=True)
    kb_dir.mkdir(parents=True, exist_ok=True)

    seen_names: set[str] = set()
    for src in sorted(incoming_dir.glob("*.md")):
        if src.name.lower() == "readme.md":
            continue
        stats.scanned += 1
        seen_names.add(src.name)
        file_hash = sha256_file(src)
        rel_incoming = str(src.relative_to(ROOT))
        kb_path = kb_dir / src.name
        rel_kb = str(kb_path.relative_to(ROOT))
        prev = files_meta.get(src.name)

        try:
            if prev and prev.get("sha256") == file_hash:
                stats.unchanged.append(src.name)
                continue

            shutil.copy2(src, kb_path)
            files_meta[src.name] = {
                "sha256": file_hash,
                "incoming_path": rel_incoming,
                "kb_path": rel_kb,
                "synced_at": datetime.now(UTC).isoformat(),
            }

            if prev:
                stats.updated.append(src.name)
            else:
                stats.added.append(src.name)
        except OSError as exc:
            stats.errors.append(f"{src.name}: {exc}")

    if remove_missing:
        for name, meta in list(files_meta.items()):
            if name in seen_names:
                continue
            kb_path = ROOT / meta.get("kb_path", f"knowledge_base/{name}")
            if kb_path.exists():
                kb_path.unlink()
                stats.removed_from_kb.append(name)
            del files_meta[name]

    save_manifest(manifest_path, manifest)
    return stats


def format_report(report: UpdateReport) -> str:
    sync = report.sync
    lines = [
        f"index update at {report.finished_at or report.started_at}",
        f"status={report.status} duration={report.duration_sec:.1f}s",
        f"scanned={sync.scanned} added={len(sync.added)} updated={len(sync.updated)} "
        f"unchanged={len(sync.unchanged)} removed={len(sync.removed_from_kb)}",
    ]
    if sync.added:
        lines.append("new files: " + ", ".join(sync.added))
    if sync.updated:
        lines.append("changed files: " + ", ".join(sync.updated))
    if sync.removed_from_kb:
        lines.append("removed from kb: " + ", ".join(sync.removed_from_kb))
    if report.index_rebuilt:
        lines.append(
            f"index rebuilt: chunks {report.chunks_before} -> {report.chunks_after}, "
            f"faiss.index {report.index_size_bytes} bytes"
        )
    else:
        lines.append("index rebuild skipped (no document changes)")
    if sync.errors:
        lines.append(f"errors ({len(sync.errors)}):")
        lines.extend(f"  - {err}" for err in sync.errors)
    return "\n".join(lines)


def run_update(
    incoming_dir: Path,
    kb_dir: Path,
    index_dir: Path,
    manifest_path: Path,
    log_path: Path | None,
    remove_missing: bool,
    force_rebuild: bool,
) -> UpdateReport:
    started = datetime.now(UTC)
    report = UpdateReport(started_at=started.isoformat())
    report.chunks_before = chunk_count(index_dir)

    report.sync = sync_incoming(incoming_dir, kb_dir, manifest_path, remove_missing)
    has_changes = bool(
        report.sync.added
        or report.sync.updated
        or report.sync.removed_from_kb
        or report.sync.errors
    )

    if force_rebuild or has_changes:
        if report.sync.errors and not force_rebuild:
            report.status = "partial"
        else:
            try:
                cmd_build(kb_dir, index_dir)
                report.index_rebuilt = True
                report.chunks_after = chunk_count(index_dir)
                report.index_size_bytes = index_size(index_dir)
            except Exception as exc:  # noqa: BLE001
                report.status = "error"
                report.sync.errors.append(f"index build: {exc}")

    finished = datetime.now(UTC)
    report.finished_at = finished.isoformat()
    report.duration_sec = (finished - started).total_seconds()

    if report.sync.errors and report.status == "ok":
        report.status = "partial" if report.index_rebuilt else "error"

    text = format_report(report)
    print(text)
    if log_path:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("a", encoding="utf-8") as fh:
            fh.write(text + "\n\n")

    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Ежедневное обновление KB и FAISS-индекса")
    parser.add_argument("--incoming", type=Path, default=INCOMING_DIR, help="источник новых .md")
    parser.add_argument("--kb", type=Path, default=KB_DIR)
    parser.add_argument("--index", type=Path, default=INDEX_DIR)
    parser.add_argument("--manifest", type=Path, default=MANIFEST_PATH)
    parser.add_argument("--log", type=Path, default=DEFAULT_LOG, help="файл лога (append)")
    parser.add_argument("--no-log-file", action="store_true", help="только stdout")
    parser.add_argument(
        "--remove-missing",
        action="store_true",
        help="удалять из knowledge_base файлы, исчезнувшие из incoming",
    )
    parser.add_argument(
        "--force-rebuild",
        action="store_true",
        help="пересобрать индекс даже без изменений документов",
    )
    args = parser.parse_args()

    log_path = None if args.no_log_file else args.log
    report = run_update(
        incoming_dir=args.incoming,
        kb_dir=args.kb,
        index_dir=args.index,
        manifest_path=args.manifest,
        log_path=log_path,
        remove_missing=args.remove_missing,
        force_rebuild=args.force_rebuild,
    )

    if report.status == "error":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
