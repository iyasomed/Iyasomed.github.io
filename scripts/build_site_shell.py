#!/usr/bin/env python3
"""Generate static pages from content-only article sources and shared shell files.

Article sources live in content/articles and contain only SEO head metadata,
breadcrumbs, TOC, article content and article-specific body-tail scripts.
Public HTML remains at the original articles/*.html URLs.
"""
from pathlib import Path
import re
import sys
from html import escape, unescape

ROOT = Path(__file__).resolve().parents[1]
INCLUDES = ROOT / "includes"
TEMPLATE_PATH = ROOT / "templates" / "article.html"
SOURCES = ROOT / "content" / "articles"
HEADER = (INCLUDES / "header.html").read_text(encoding="utf-8").rstrip()
FOOTER = (INCLUDES / "footer.html").read_text(encoding="utf-8").rstrip()
TEMPLATE = TEMPLATE_PATH.read_text(encoding="utf-8")
HEADER_RE = re.compile(r'<header class="site-header">[\s\S]*?</header>', re.I)
FOOTER_RE = re.compile(r'<footer class="site-footer">[\s\S]*?</footer>', re.I)
HEAD_RE = re.compile(r'<head\b[^>]*>([\s\S]*?)</head\s*>', re.I)
BODY_OPEN_RE = re.compile(r'<body\b[^>]*>', re.I)
BODY_CLOSE_RE = re.compile(r'</body\s*>', re.I)
BREADCRUMBS_RE = re.compile(r'<div\b[^>]*class=["\'][^"\']*breadcrumbs[^"\']*["\'][^>]*>[\s\S]*?</div>', re.I)
TOC_RE = re.compile(r'<aside\b[^>]*class=["\'][^"\']*article-toc[^"\']*["\'][^>]*>[\s\S]*?</aside>', re.I)
ARTICLE_RE = re.compile(r'<article\b[^>]*>[\s\S]*?</article>', re.I)
CONTAINER_OPEN_RE = re.compile(r'<div\b[^>]*class=["\'][^"\']*container[^"\']*["\'][^>]*>', re.I)
CONTAINER_CLOSE_RE = re.compile(r'</div\s*>(?=\s*(?:<div\s+id=["\']backToTop|$))', re.I)
BACK_TO_TOP_RE = re.compile(r'<div\s+id=["\']backToTop["\'][\s\S]*?</div>', re.I)
ARTICLE_PAGINATION_RE = re.compile(r'<nav\b(?=[^>]*class=["\'][^"\']*\barticle-pagination\b)[^>]*>[\s\S]*?</nav>', re.I)
DOCTYPE = "<!doctype html>"
HTML_OPEN = '<html lang="en">'
BODY_OPEN = "<body>"

# These eight articles must keep the site's standard layout without a
# generated "Related Reading" block. Sanitize canonical sources before
# rendering so the block cannot be reintroduced by this build workflow.
RELATED_READING_PAGES = {
    "what-factors-affect-the-driving-range-of-an-electric-wheelchair.html",
    "best-practices-for-charging-and-maintaining-electric-wheelchair-batteries.html",
    "10-important-safety-features-of-modern-electric-wheelchairs.html",
    "what-determines-the-climbing-ability-of-an-electric-wheelchair.html",
    "what-factors-determine-electric-wheelchair-speed.html",
    "how-do-electromagnetic-brakes-work-in-electric-wheelchairs.html",
    "how-much-motor-power-does-an-electric-wheelchair-need.html",
    "understanding-waterproof-ratings-for-electric-wheelchairs.html",
}
RELATED_TOC_RE = re.compile(
    r"""<li\b[^>]*>\s*<a\b[^>]*href=["']#related-reading["'][^>]*>[\s\S]*?</a>\s*</li>\s*""",
    re.I,
)
RELATED_SECTION_RE = re.compile(
    r"""\s*<h2\b(?=[^>]*id=["']related-reading["'])[^>]*>[\s\S]*?</ul>\s*""",
    re.I,
)


def remove_related_reading(source):
    source = RELATED_TOC_RE.sub("", source, count=1)
    return RELATED_SECTION_RE.sub("", source, count=1)


def replace_slots(template, values):
    for key, value in values.items():
        template = template.replace("{{" + key + "}}", value)
    leftovers = re.findall(r"{{[A-Z_]+}}", template)
    if leftovers:
        raise ValueError("unfilled template slots: " + ", ".join(leftovers))
    return template


def article_title(page_name):
    source_path = SOURCES / page_name
    source = source_path.read_text(encoding="utf-8")
    match = re.search(r"<h1\b[^>]*>([\s\S]*?)</h1>", source, re.I)
    if not match:
        return page_name.rsplit(".", 1)[0].replace("-", " ").title()
    title = re.sub(r"<[^>]+>", "", match.group(1))
    return unescape(re.sub(r"\s+", " ", title)).strip()


def article_pagination(page_name, ordered_pages):
    """Link each article to its immediate neighbors in the blog's displayed order."""
    try:
        index = ordered_pages.index(page_name)
    except ValueError:
        return ""

    previous_page = ordered_pages[index - 1] if index > 0 else "how-are-wheelchairs-manufactured-a-step-by-step-guide.html"
    next_page = ordered_pages[index + 1] if index + 1 < len(ordered_pages) else None

    def item(label, target, alignment):
        if not target:
            return '<div class="article-pagination__item article-pagination__item--empty"></div>'
        title = escape(article_title(target))
        href = escape(target, quote=True)
        return (
            f'<div class="article-pagination__item article-pagination__item--{alignment}">'
            f'<span class="article-pagination__label">{label}</span>'
            f'<a class="article-pagination__title" href="{href}">{title}</a>'
            '</div>'
        )

    return (
        '<nav class="article-pagination" aria-label="Article navigation">'
        f'{item("Previous Article", previous_page, "previous")}'
        f'{item("Next Article", next_page, "next")}'
        '</nav>'
    )


def render_article(page, source, relative_root, article_nav):
    head_match = HEAD_RE.search(source)
    if not head_match:
        raise ValueError("missing SEO head metadata in content source")
    fragment = source[head_match.end():]
    breadcrumbs_match = BREADCRUMBS_RE.search(fragment)
    toc_match = TOC_RE.search(fragment)
    article_match = ARTICLE_RE.search(fragment)
    container_open_match = CONTAINER_OPEN_RE.search(fragment)
    if not (toc_match and article_match and container_open_match):
        raise ValueError("missing article container, static TOC or article body")
    if not (container_open_match.end() <= toc_match.start() < toc_match.end()
            <= article_match.start() < article_match.end()):
        raise ValueError("expected TOC and article inside the article container")
    close_matches = list(CONTAINER_CLOSE_RE.finditer(fragment, article_match.end()))
    if not close_matches:
        raise ValueError("cannot locate article container closing tag")
    container_close_match = close_matches[0]
    if breadcrumbs_match and breadcrumbs_match.start() > container_open_match.start():
        raise ValueError("breadcrumbs must precede the article container")
    back_match = BACK_TO_TOP_RE.search(fragment, container_close_match.end())
    container_inner_start = container_open_match.end()
    tail_start = back_match.end() if back_match else container_close_match.end()
    tail = fragment[tail_start:].strip()
    if re.search(r'<script\b[^>]*src=["\'][^"\']*assets/js/script\.js', tail, re.I):
        raise ValueError("shared site JavaScript must not be duplicated in article source")
    values = {
        "DOCTYPE": DOCTYPE,
        "HTML_OPEN": HTML_OPEN,
        "HEAD_CONTENT": head_match.group(1).strip(),
        "BODY_OPEN": BODY_OPEN,
        "HEADER": HEADER.replace("{{ROOT}}", relative_root),
        "BREADCRUMBS": breadcrumbs_match.group(0) if breadcrumbs_match else "",
        "CONTAINER_OPEN": container_open_match.group(0),
        "CONTAINER_BEFORE_TOC": fragment[container_inner_start:toc_match.start()],
        "TOC": toc_match.group(0),
        "CONTAINER_BETWEEN_TOC_ARTICLE": fragment[toc_match.end():article_match.start()],
        "ARTICLE": article_match.group(0),
        "ARTICLE_NAV": article_nav,
        "CONTAINER_AFTER_ARTICLE": ARTICLE_PAGINATION_RE.sub("", fragment[article_match.end():container_close_match.start()]),
        "CONTAINER_CLOSE": container_close_match.group(0),
        "BACK_TO_TOP": back_match.group(0) if back_match else "",
        "FOOTER": FOOTER.replace("{{ROOT}}", relative_root),
        "BODY_TAIL": tail,
        "ROOT": relative_root,
    }
    return replace_slots(TEMPLATE, values)


def update_non_article_shell(original, relative_root):
    expected_header = HEADER.replace("{{ROOT}}", relative_root)
    expected_footer = FOOTER.replace("{{ROOT}}", relative_root)
    updated = HEADER_RE.sub(lambda _: expected_header, original, count=1)
    updated = FOOTER_RE.sub(lambda _: expected_footer, updated, count=1)
    if not HEADER_RE.search(updated):
        updated, count = BODY_OPEN_RE.subn(
            lambda match: match.group(0) + "\n" + expected_header, updated, count=1
        )
        if not count:
            raise ValueError("cannot locate body start for shared header")
    if not FOOTER_RE.search(updated):
        updated, count = BODY_CLOSE_RE.subn(
            lambda match: expected_footer + "\n" + match.group(0), updated, count=1
        )
        if not count:
            raise ValueError("cannot locate body end for shared footer")
    if len(HEADER_RE.findall(updated)) != 1 or len(FOOTER_RE.findall(updated)) != 1:
        raise ValueError("expected exactly one shared header and footer")
    return updated


def main():
    from migrate_article_sources import migrate_all
    migrate_all()
    changed, skipped, errors = [], [], []
    blog_html = (ROOT / "blog.html").read_text(encoding="utf-8")
    ordered_pages = re.findall(r"""href=["'](?:\./)?articles/([^"']+\.html)["']""", blog_html, re.I)
    ordered_pages = list(dict.fromkeys(ordered_pages))
    for source in sorted(SOURCES.glob("*.html")):
        page = ROOT / "articles" / source.name
        relative_root = "../"
        try:
            source_text = source.read_text(encoding="utf-8")
            if source.name in RELATED_READING_PAGES:
                cleaned_source = remove_related_reading(source_text)
                if cleaned_source != source_text:
                    source.write_text(cleaned_source, encoding="utf-8", newline="\n")
                source_text = cleaned_source
            updated = render_article(page, source_text, relative_root, article_pagination(source.name, ordered_pages))
        except (OSError, ValueError) as exc:
            errors.append(f"{source.relative_to(ROOT)}: {exc}")
            continue
        original = page.read_text(encoding="utf-8") if page.exists() else ""
        if updated != original:
            page.write_text(updated, encoding="utf-8", newline="\n")
            changed.append(page.relative_to(ROOT).as_posix())

    for page in sorted(ROOT.glob("*.html")):
        if page.name == "404.html":
            continue
        original = page.read_text(encoding="utf-8")
        if not HEADER_RE.search(original) and not FOOTER_RE.search(original):
            skipped.append(page.name)
            continue
        try:
            updated = update_non_article_shell(original, "./")
        except ValueError as exc:
            errors.append(f"{page.name}: {exc}")
            continue
        if updated != original:
            page.write_text(updated, encoding="utf-8", newline="\n")
            changed.append(page.name)

    if errors:
        for error in errors:
            print("ERROR: " + error)
        return 1
    print(f"Generated shared-shell HTML for {len(changed)} page(s).")
    if skipped:
        print(f"Skipped {len(skipped)} non-shell page(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
