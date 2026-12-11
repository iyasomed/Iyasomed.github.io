#!/usr/bin/env python3
"""Build static pages from the shared article layout without changing page content.

Article-specific metadata, breadcrumb text, TOC entries, and article markup remain
in each article file. The shared template owns the document/body structure and
the shared header/footer. Output stays plain HTML for GitHub Pages and crawlers.
"""
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
INCLUDES = ROOT / "includes"
TEMPLATE_PATH = ROOT / "templates" / "article.html"
HEADER = (INCLUDES / "header.html").read_text(encoding="utf-8").rstrip()
FOOTER = (INCLUDES / "footer.html").read_text(encoding="utf-8").rstrip()
TEMPLATE = TEMPLATE_PATH.read_text(encoding="utf-8")
HEADER_RE = re.compile(r'<header class="site-header">[\\s\\S]*?</header>', re.I)
FOOTER_RE = re.compile(r'<footer class="site-footer">[\\s\\S]*?</footer>', re.I)
DOCTYPE_RE = re.compile(r'<!doctype html\\s*>', re.I)
HTML_OPEN_RE = re.compile(r'<html\\b[^>]*>', re.I)
HEAD_RE = re.compile(r'<head\\b[^>]*>([\\s\\S]*?)</head\\s*>', re.I)
BODY_OPEN_RE = re.compile(r'<body\\b[^>]*>', re.I)
BODY_CLOSE_RE = re.compile(r'</body\\s*>', re.I)
BREADCRUMBS_RE = re.compile(r'<div\\b[^>]*class=["\\'][^"\\']*breadcrumbs[^"\\']*["\\'][^>]*>[\\s\\S]*?</div>', re.I)
TOC_RE = re.compile(r'<aside\\b[^>]*class=["\\'][^"\\']*article-toc[^"\\']*["\\'][^>]*>[\\s\\S]*?</aside>', re.I)
ARTICLE_RE = re.compile(r'<article\\b[^>]*>[\\s\\S]*?</article>', re.I)
CONTAINER_OPEN_RE = re.compile(r'<div\\b[^>]*class=["\\'][^"\\']*container[^"\\']*["\\'][^>]*>', re.I)
CONTAINER_CLOSE_RE = re.compile(r'</div\\s*>(?=\\s*(?:<div\\s+id=["\\']backToTop|<footer\\b))', re.I)
BACK_TO_TOP_RE = re.compile(r'<div\\s+id=["\\']backToTop["\\'][\\s\\S]*?</div>', re.I)


def replace_slots(template, values):
    for key, value in values.items():
        template = template.replace("{{" + key + "}}", value)
    leftovers = re.findall(r"{{[A-Z_]+}}", template)
    if leftovers:
        raise ValueError("unfilled template slots: " + ", ".join(leftovers))
    return template


def render_article(page, original, relative_root):
    def required(pattern, label, source=original):
        match = pattern.search(source)
        if not match:
            raise ValueError(f"missing {label}")
        return match

    doctype = required(DOCTYPE_RE, "doctype").group(0)
    html_open = required(HTML_OPEN_RE, "html opening tag").group(0)
    head = required(HEAD_RE, "head section").group(1)
    body_open = required(BODY_OPEN_RE, "body opening tag").group(0)
    article_match = required(ARTICLE_RE, "article element")
    toc_match = required(TOC_RE, "article TOC")
    container_open_match = required(CONTAINER_OPEN_RE, "article container")

    if not (container_open_match.end() <= toc_match.start() < toc_match.end()
            <= article_match.start() < article_match.end()):
        raise ValueError("expected TOC and article inside the article container")

    close_matches = list(CONTAINER_CLOSE_RE.finditer(original, article_match.end()))
    if not close_matches:
        raise ValueError("cannot locate article container closing tag")
    container_close_match = close_matches[0]

    breadcrumbs_match = BREADCRUMBS_RE.search(original)
    if breadcrumbs_match and breadcrumbs_match.start() > container_open_match.start():
        raise ValueError("breadcrumbs must precede the article container")

    footer_match = required(FOOTER_RE, "site footer")
    if footer_match.start() < container_close_match.end():
        raise ValueError("site footer appears before article container ends")
    back_match = BACK_TO_TOP_RE.search(original, container_close_match.end(), footer_match.start())
    body_close_match = required(BODY_CLOSE_RE, "body closing tag")

    container_inner_start = container_open_match.end()
    values = {
        "DOCTYPE": doctype,
        "HTML_OPEN": html_open,
        "HEAD_CONTENT": head.strip(),
        "BODY_OPEN": body_open,
        "HEADER": HEADER.replace("{{ROOT}}", relative_root),
        "BREADCRUMBS": breadcrumbs_match.group(0) if breadcrumbs_match else "",
        "CONTAINER_OPEN": container_open_match.group(0),
        "CONTAINER_BEFORE_TOC": original[container_inner_start:toc_match.start()],
        "TOC": toc_match.group(0),
        "CONTAINER_BETWEEN_TOC_ARTICLE": original[toc_match.end():article_match.start()],
        "ARTICLE": article_match.group(0),
        "CONTAINER_AFTER_ARTICLE": original[article_match.end():container_close_match.start()],
        "CONTAINER_CLOSE": container_close_match.group(0),
        "BACK_TO_TOP": back_match.group(0) if back_match else "",
        "FOOTER": FOOTER.replace("{{ROOT}}", relative_root),
        "BODY_TAIL": original[footer_match.end():body_close_match.start()].strip(),
    }
    return replace_slots(TEMPLATE, values)


def update_non_article_shell(original, relative_root):
    expected_header = HEADER.replace("{{ROOT}}", relative_root)
    expected_footer = FOOTER.replace("{{ROOT}}", relative_root)
    updated = HEADER_RE.sub(lambda _: expected_header, original, count=1)
    updated = FOOTER_RE.sub(lambda _: expected_footer, updated, count=1)
    if not HEADER_RE.search(updated):
        updated, count = BODY_OPEN_RE.subn(
            lambda match: match.group(0) + "\\n" + expected_header, updated, count=1
        )
        if not count:
            raise ValueError("cannot locate body start for shared header")
    if not FOOTER_RE.search(updated):
        updated, count = BODY_CLOSE_RE.subn(
            lambda match: expected_footer + "\\n" + match.group(0), updated, count=1
        )
        if not count:
            raise ValueError("cannot locate body end for shared footer")
    if len(HEADER_RE.findall(updated)) != 1 or len(FOOTER_RE.findall(updated)) != 1:
        raise ValueError("expected exactly one shared header and footer")
    return updated


def main():
    changed, skipped, errors = [], [], []
    for page in sorted(ROOT.rglob("*.html")):
        relative_path = page.relative_to(ROOT)
        if any(part.startswith(".") for part in relative_path.parts):
            continue
        if relative_path.parts[0] in {"includes", "templates"} or page == ROOT / "404.html":
            continue

        original = page.read_text(encoding="utf-8")
        relative_root = "../" if page.parent != ROOT else "./"
        try:
            if relative_path.parts[0] == "articles":
                updated = render_article(page, original, relative_root)
            else:
                if not HEADER_RE.search(original) and not FOOTER_RE.search(original):
                    skipped.append(relative_path.as_posix())
                    continue
                updated = update_non_article_shell(original, relative_root)
        except ValueError as exc:
            errors.append(f"{relative_path}: {exc}")
            continue

        if updated != original:
            page.write_text(updated, encoding="utf-8", newline="\\n")
            changed.append(relative_path.as_posix())

    if errors:
        for error in errors:
            print("ERROR: " + error)
        return 1
    print(f"Shared article template and site shell generated for {len(changed)} page(s).")
    if skipped:
        print(f"Skipped {len(skipped)} HTML file(s) without the shared shell: {len(skipped)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
