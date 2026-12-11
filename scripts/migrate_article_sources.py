#!/usr/bin/env python3
"""Move legacy full-page article HTML into content-only source fragments.

The first build migrates existing pages once. Public articles remain generated
HTML at their original /articles/*.html URLs.
"""
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
ARTICLES = ROOT / "articles"
SOURCES = ROOT / "content" / "articles"
HEAD = re.compile(r"<head\\b[^>]*>([\\s\\S]*?)</head\\s*>", re.I)
BODY_OPEN = re.compile(r"<body\\b[^>]*>", re.I)
BODY_CLOSE = re.compile(r"</body\\s*>", re.I)
HEADER = re.compile(r'<header class="site-header">[\\s\\S]*?</header>', re.I)
FOOTER = re.compile(r'<footer class="site-footer">[\\s\\S]*?</footer>', re.I)
SHARED_SCRIPT = re.compile(r'<script\\b(?=[^>]*src=[\\"\'][^\\"\']*assets/js/script\\.js(?:[?#][^\\"\']*)?[\\"\'])[^>]*>\\s*</script\\s*>', re.I)


def migrate_one(page):
    target = SOURCES / page.name
    if target.exists():
        return "existing"
    html = page.read_text(encoding="utf-8")
    head = HEAD.search(html)
    body = BODY_OPEN.search(html)
    body_end = BODY_CLOSE.search(html)
    header = HEADER.search(html)
    footer = FOOTER.search(html)
    missing = [name for name, match in (("head", head), ("body", body),
               ("body close", body_end), ("shared header", header),
               ("shared footer", footer)) if not match]
    if missing:
        raise ValueError(f"{page.relative_to(ROOT)}: missing " + ", ".join(missing))
    if not (body.end() <= header.start() < header.end() <= footer.start() < footer.end() <= body_end.start()):
        raise ValueError(f"{page.relative_to(ROOT)}: unexpected shell element order")
    fragment = html[body.end():header.start()] + html[header.end():footer.start()] + html[footer.end():body_end.start()]
    fragment = SHARED_SCRIPT.sub("", fragment)
    fragment = fragment.strip()
    if not re.search(r"<article\\b", fragment, re.I) or not re.search(r'class=[\\"\'][^\\"\']*article-toc', fragment, re.I):
        raise ValueError(f"{page.relative_to(ROOT)}: article or static TOC missing")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("<head>\\n" + head.group(1).strip() + "\\n</head>\\n" + fragment + "\\n", encoding="utf-8", newline="\\n")
    return "migrated"


def migrate_all():
    pages = sorted(ARTICLES.glob("*.html"))
    migrated = 0
    for page in pages:
        status = migrate_one(page)
        migrated += status == "migrated"
    if not pages:
        raise ValueError("No public article HTML files found")
    if len(list(SOURCES.glob("*.html"))) != len(pages):
        raise ValueError("Source article count does not match public article count")
    print(f"Article sources ready: {len(pages)} total, {migrated} newly separated.")
    return len(pages)


if __name__ == "__main__":
    try:
        migrate_all()
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}")
        sys.exit(1)
