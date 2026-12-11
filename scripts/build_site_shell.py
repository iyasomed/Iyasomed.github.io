#!/usr/bin/env python3
"""Generate the shared IYASOCARE header and footer into static HTML pages.

The include files are the single source of truth. Generated HTML remains fully
static so GitHub Pages, search crawlers, and visitors receive complete markup.
"""
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
INCLUDES = ROOT / "includes"
HEADER = (INCLUDES / "header.html").read_text(encoding="utf-8").rstrip()
FOOTER = (INCLUDES / "footer.html").read_text(encoding="utf-8").rstrip()
HEADER_RE = re.compile(r'<header class="site-header">[\s\S]*?</header>')
FOOTER_RE = re.compile(r'<footer class="site-footer">[\s\S]*?</footer>')


def main():
    changed = []
    skipped = []
    errors = []
    for page in sorted(ROOT.rglob("*.html")):
        if any(part.startswith(".") for part in page.relative_to(ROOT).parts):
            continue
        if page == ROOT / "404.html":
            continue
        original = page.read_text(encoding="utf-8")
        has_header = bool(HEADER_RE.search(original))
        has_footer = bool(FOOTER_RE.search(original))
        if not has_header and not has_footer:
            skipped.append(page.relative_to(ROOT).as_posix())
            continue
        if has_header != has_footer:
            errors.append(f"{page.relative_to(ROOT)}: header/footer pair is incomplete")
            continue

        relative_root = "../" if page.parent != ROOT else "./"
        expected = HEADER.replace("{{ROOT}}", relative_root)
        expected_footer = FOOTER.replace("{{ROOT}}", relative_root)
        updated = HEADER_RE.sub(lambda _: expected, original, count=1)
        updated = FOOTER_RE.sub(lambda _: expected_footer, updated, count=1)

        if len(HEADER_RE.findall(updated)) != 1 or len(FOOTER_RE.findall(updated)) != 1:
            errors.append(f"{page.relative_to(ROOT)}: multiple shared shell blocks found")
            continue
        if updated != original:
            page.write_text(updated, encoding="utf-8", newline="\n")
            changed.append(page.relative_to(ROOT).as_posix())

    if errors:
        for error in errors:
            print(f"ERROR: {error}")
        return 1

    print(f"Shared site shell generated for {len(changed)} page(s).")
    if skipped:
        print(f"Skipped {len(skipped)} HTML file(s) without the shared shell.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
