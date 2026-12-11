#!/usr/bin/env python3
"""Validate sitemap entries, HTML structure, local assets, and shared CSS."""
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlparse
import posixpath
import re
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
SITEMAP = ROOT / "sitemap.xml"
EXPECTED_HOST = "iyasomed.github.io"
NS = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}


class SiteParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.canonical = None
        self.h1_count = 0
        self.html_count = 0
        self.body_count = 0
        self.article_count = 0
        self.ids = []
        self.local_assets = []

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        values = dict(attrs)
        if "id" in values:
            self.ids.append(values["id"])
        if tag == "html":
            self.html_count += 1
        elif tag == "body":
            self.body_count += 1
        elif tag == "article":
            self.article_count += 1
        elif tag == "h1":
            self.h1_count += 1
        elif tag == "link":
            rel = values.get("rel", "").lower().split()
            href = values.get("href", "")
            if "canonical" in rel:
                self.canonical = href
            if "stylesheet" in rel and href:
                self.local_assets.append(href)
        elif tag == "script" and values.get("src"):
            self.local_assets.append(values["src"])


def fail(message):
    print(f"ERROR: {message}")
    return 1


def validate_css(path):
    css = path.read_text(encoding="utf-8")
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    css = re.sub(r"""(["'])(?:\\.|(?!\1).)*\1""", "", css)
    if css.count("{") != css.count("}"):
        return f"Unbalanced CSS braces in {path.relative_to(ROOT)}"
    return None


def main():
    if not SITEMAP.is_file():
        return fail("sitemap.xml is missing")
    try:
        root = ET.parse(SITEMAP).getroot()
    except ET.ParseError as exc:
        return fail(f"sitemap.xml is not valid XML: {exc}")

    urls = [node.text.strip() for node in root.findall("sm:url/sm:loc", NS) if node.text]
    if not urls:
        return fail("sitemap.xml contains no URL entries")
    if len(urls) != len(set(urls)):
        return fail("sitemap.xml contains duplicate URLs")

    errors = []
    checked = 0
    for url in urls:
        parsed = urlparse(url)
        if parsed.scheme != "https" or parsed.netloc != EXPECTED_HOST:
            errors.append(f"Unexpected sitemap URL host or scheme: {url}")
            continue

        relative = unquote(parsed.path).lstrip("/") or "index.html"
        target = ROOT / relative
        if not target.is_file():
            errors.append(f"Sitemap URL has no matching file: {url}")
            continue
        try:
            html = target.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            errors.append(f"HTML file is not UTF-8: {relative}")
            continue

        parser = SiteParser()
        parser.feed(html)
        checked += 1

        if parser.html_count != 1 or parser.body_count != 1:
            errors.append(
                f"Expected one html and body element in {relative}; "
                f"found html={parser.html_count}, body={parser.body_count}"
            )
        if relative.startswith("articles/"):
            if parser.article_count != 1:
                errors.append(
                    f"Expected exactly one article element in {relative}, "
                    f"found {parser.article_count}"
                )
            if parser.h1_count != 1:
                errors.append(
                    f"Expected exactly one H1 in {relative}, found {parser.h1_count}"
                )

            article_match = re.search(
                r"""<article\b[^>]*>([\s\S]*?)</article>""", html, re.I
            )
            toc_match = re.search(
                r"""<aside\b[^>]*class=["'][^"']*article-toc[^"']*["'][^>]*>([\s\S]*?)</aside>""",
                html,
                re.I,
            )
            if not toc_match:
                errors.append(f"Missing static article table of contents: {relative}")
            elif article_match:
                article_html = article_match.group(1)
                article_h2_ids = set(
                    re.findall(r"""<h2\b[^>]*\bid=["']([^"']+)""", article_html, re.I)
                )
                toc_targets = re.findall(
                    r"""href=["']#([^"']+)""", toc_match.group(1), re.I
                )
                invalid_targets = sorted(set(toc_targets) - article_h2_ids)
                if invalid_targets:
                    errors.append(
                        f"TOC links must target article H2 headings in {relative}: "
                        f"{', '.join(invalid_targets)}"
                    )

        duplicates = sorted({item for item in parser.ids if parser.ids.count(item) > 1})
        if duplicates:
            errors.append(f"Duplicate HTML id values in {relative}: {', '.join(duplicates)}")

        if not parser.canonical:
            errors.append(f"Missing canonical tag: {relative}")
        elif parser.canonical.rstrip("/") != url.rstrip("/"):
            errors.append(
                f"Canonical does not match sitemap URL in {relative}: "
                f"{parser.canonical} != {url}"
            )

        for asset in parser.local_assets:
            asset_url = urlparse(asset)
            if asset_url.scheme or asset_url.netloc or asset.startswith("data:"):
                continue
            asset_path = unquote(asset_url.path)
            if not asset_path:
                continue
            resolved = (
                asset_path.lstrip("/")
                if asset_path.startswith("/")
                else posixpath.normpath(posixpath.join(posixpath.dirname(relative), asset_path))
            )
            if not (ROOT / resolved).is_file():
                errors.append(f"Missing local CSS/JS asset in {relative}: {asset}")

    # Source files must remain content-only while generated public URLs stay intact.
    source_dir = ROOT / "content" / "articles"
    source_files = sorted(source_dir.glob("*.html")) if source_dir.is_dir() else []
    public_articles = {
        Path(unquote(urlparse(url).path)).name
        for url in urls
        if urlparse(url).path.startswith("/articles/")
    }
    source_names = {path.name for path in source_files}
    if source_names != public_articles:
        missing_sources = sorted(public_articles - source_names)
        orphan_sources = sorted(source_names - public_articles)
        if missing_sources:
            errors.append("Missing content sources: " + ", ".join(missing_sources))
        if orphan_sources:
            errors.append("Content sources without sitemap URLs: " + ", ".join(orphan_sources))
    for source_path in source_files:
        source = source_path.read_text(encoding="utf-8")
        if re.search(r"<!doctype\\s+html|<html\\b|<body\\b|<header\\b|<footer\\b", source, re.I):
            errors.append(f"Article source contains shared page-shell markup: {source_path.relative_to(ROOT)}")
        if not re.search(r"<head\\b[\\s\\S]*?</head\\s*>", source, re.I):
            errors.append(f"Article source is missing SEO metadata head: {source_path.relative_to(ROOT)}")
        if not re.search(r"<article\\b", source, re.I) or not re.search(r'class=["'][^"']*article-toc', source, re.I):
            errors.append(f"Article source is missing its article body or TOC: {source_path.relative_to(ROOT)}")

    for css_path in (ROOT / "assets" / "css").glob("*.css"):
        css_error = validate_css(css_path)
        if css_error:
            errors.append(css_error)

    if errors:
        for error in errors:
            print(f"ERROR: {error}")
        return 1

    print(
        f"OK: validated {checked} sitemap pages, HTML structure, unique IDs, "
        "canonical URLs, local CSS/JS assets, and CSS brace balance."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
