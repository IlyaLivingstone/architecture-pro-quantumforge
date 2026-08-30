#!/usr/bin/env python3.12
"""Скачивает статьи с вики, чистит текст и подменяет термины."""

from __future__ import annotations

import json
import re
import time
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGES_FILE = Path(__file__).with_name("pages.json")
TERMS_FILE = ROOT / "terms_map.json"
OUTPUT_DIR = ROOT / "knowledge_base"
WIKI_API = "https://starwars.fandom.com/api.php"
USER_AGENT = "Mozilla/5.0 (compatible; YP-sprint7-kb/1.0)"
MAX_PARAGRAPHS = 28
MIN_CHARS = 600

SKIP_PREFIXES = (
    "For other uses",
    "This article",
    "Parts of this article",
    "It is requested",
    "I have a bad feeling",
    "Please help Wookieepedia",
    "Once you have fixed",
    "See this article",
)


class ParagraphExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.in_p = False
        self.cur: list[str] = []
        self.paragraphs: list[str] = []

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag == "p":
            self.in_p = True
            self.cur = []

    def handle_endtag(self, tag: str) -> None:
        if tag == "p" and self.in_p:
            text = " ".join(part for part in self.cur if part).strip()
            if text:
                self.paragraphs.append(text)
            self.in_p = False

    def handle_data(self, data: str) -> None:
        if self.in_p:
            chunk = data.strip()
            if chunk:
                self.cur.append(chunk)


def slugify(title: str) -> str:
    slug = title.lower()
    slug = re.sub(r"[^a-z0-9]+", "_", slug)
    return slug.strip("_")


def fetch_html(title: str) -> str:
    params = {
        "action": "parse",
        "format": "json",
        "prop": "text",
        "redirects": "1",
        "page": title,
    }
    url = WIKI_API + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=45) as resp:
        payload = json.load(resp)

    if "error" in payload:
        raise ValueError(payload["error"].get("info", "wiki error"))

    return payload["parse"]["text"]["*"]


def html_to_text(html: str) -> str:
    match = re.search(r'<div class="mw-parser-output">(.*)</div>\s*$', html, re.S)
    block = match.group(1) if match else html

    parser = ParagraphExtractor()
    parser.feed(block)

    selected: list[str] = []
    for para in parser.paragraphs:
        if any(para.startswith(prefix) for prefix in SKIP_PREFIXES):
            continue
        if len(para) < 45:
            continue
        selected.append(para)
        if len(selected) >= MAX_PARAGRAPHS:
            break

    text = "\n\n".join(selected)
    text = re.sub(r"\[\d+\]", "", text)
    text = re.sub(r"\s+'", " '", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def apply_replacements(text: str, mapping: dict[str, str]) -> str:
    for original, replacement in sorted(mapping.items(), key=lambda x: len(x[0]), reverse=True):
        pattern = r"\b" + re.escape(original) + r"\b"
        text = re.sub(pattern, replacement, text, flags=re.IGNORECASE)
    return text


def main() -> None:
    pages: list[str] = json.loads(PAGES_FILE.read_text(encoding="utf-8"))
    terms_data = json.loads(TERMS_FILE.read_text(encoding="utf-8"))
    mapping: dict[str, str] = terms_data["replacements"]

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    ok = 0
    errors: list[str] = []

    for title in pages:
        try:
            html = fetch_html(title)
            cleaned = html_to_text(html)
            if len(cleaned) < MIN_CHARS:
                raise ValueError(f"мало текста ({len(cleaned)} символов)")

            renamed = apply_replacements(cleaned, mapping)
            display_title = apply_replacements(title, mapping)
            body = f"# {display_title}\n\n{renamed}\n"

            out_path = OUTPUT_DIR / f"{slugify(title)}.md"
            out_path.write_text(body, encoding="utf-8")
            ok += 1
            print(f"ok: {title} -> {out_path.name} ({len(body)} chars)")
            time.sleep(0.35)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{title}: {exc}")
            print(f"skip: {title} ({exc})")

    print(f"\nготово: {ok} файлов в {OUTPUT_DIR}")
    if errors:
        print("ошибки:")
        for line in errors:
            print(" -", line)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
