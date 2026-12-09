#!/usr/bin/env python3
"""Validate the public sitemap against files and canonical tags."""
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlparse
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
SITEMAP = ROOT / "sitemap.xml"
EXPECTED_HOST = "iyasomed.github.io"
NS = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}


class HeadParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.canonical = None
        self.h1_count = 0

    def handle_starttag(self, tag, attrs):
        if tag.lower() == "h1":
            self.h1_count += 1
        if tag.lower() != "link":
            return
        values = dict(attrs)
        rel = values.get("rel", "").lower().split()
        if "canonical" in rel:
            self.canonical = values.get("href")


def fail(message):
    print(f"ERROR: {message}")
    return 1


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

        parser = HeadParser()
        parser.feed(html)
        if relative.startswith("articles/") and parser.h1_count != 1:
            errors.append(f"Expected exactly one H1 in {relative}, found {parser.h1_count}")
        if not parser.canonical:
            errors.append(f"Missing canonical tag: {relative}")
        elif parser.canonical.rstrip("/") != url.rstrip("/"):
            errors.append(
                f"Canonical does not match sitemap URL in {relative}: "
                f"{parser.canonical} != {url}"
            )

    if errors:
        for error in errors:
            print(f"ERROR: {error}")
        return 1

    print(f"OK: validated {len(urls)} sitemap URLs, files, and canonical tags.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
