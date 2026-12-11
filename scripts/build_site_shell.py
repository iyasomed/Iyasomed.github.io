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
BODY_OPEN_RE = re.compile(r'<body\b[^>]*>', re.I)
BODY_CLOSE_RE = re.compile(r'</body\s*>', re.I)


def main():
    changed = []
    skipped = []
    errors = []
    for page in sorted(ROOT.rglob("*.html")):
        relative_path = page.relative_to(ROOT)
        if any(part.startswith(".") for part in relative_path.parts):
            continue
        if relative_path.parts[0] == "includes" or page == ROOT / "404.html":
            continue

        original = page.read_text(encoding="utf-8")
        has_header = bool(HEADER_RE.search(original))
        has_footer = bool(FOOTER_RE.search(original))
        if not has_header and not has_footer:
            skipped.append(relative_path.as_posix())
            continue

        relative_root = "../" if page.parent != ROOT else "./"
        expected = HEADER.replace("{{ROOT}}", relative_root)
        expected_footer = FOOTER.replace("{{ROOT}}", relative_root)
        updated = HEADER_RE.sub(lambda _: expected, original, count=1)
        updated = FOOTER_RE.sub(lambda _: expected_footer, updated, count=1)

        if not has_header:
            updated, inserted = BODY_OPEN_RE.subn(
                lambda match: match.group(0) + "\n" + expected, updated, count=1
            )
            if not inserted:
                errors.append(f"{relative_path}: cannot locate body start for shared header")
                continue
        if not has_footer:
            updated, inserted = BODY_CLOSE_RE.subn(
                lambda match: expected_footer + "\n" + match.group(0), updated, count=1
            )
            if not inserted:
                errors.append(f"{relative_path}: cannot locate body end for shared footer")
                continue

        if len(HEADER_RE.findall(updated)) != 1 or len(FOOTER_RE.findall(updated)) != 1:
            errors.append(f"{relative_path}: expected exactly one shared header and footer")
            continue
        if updated != original:
            page.write_text(updated, encoding="utf-8", newline="\n")
            changed.append(relative_path.as_posix())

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
