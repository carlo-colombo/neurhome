#!/usr/bin/env python3
"""Snapshot the Android 17 developer guide into docs/android17 as Markdown.

Stdlib only, on purpose: this is documentation tooling that has to run on any
machine with python3, not a build dependency. The converter keeps the article
body (prose, headings, lists, tables, code blocks) and drops the doc-site chrome,
navigation and images. Re-run it when the platform docs are revised and commit
the diff, so a behaviour-change claim in a code comment can be traced to the
revision it was read from.

    python3 tools/android17_docs.py            # write to docs/android17
    python3 tools/android17_docs.py --out /tmp/a17

The `/about/versions/17/blog-release` page is deliberately not fetched: its body
is injected by JavaScript, so a static fetch yields navigation only.
"""

from __future__ import annotations

import argparse
import re
import sys
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

BASE = "https://developer.android.com"

# (path on developer.android.com, output file stem). Stems are ordered so the
# directory reads in the order the platform documents build on each other.
PAGES = [
    ("/about/versions/17", "01-overview"),
    ("/about/versions/17/summary", "02-summary"),
    ("/about/versions/17/features", "03-features"),
    ("/about/versions/17/behavior-changes-17", "04-behavior-changes-17"),
    ("/about/versions/17/behavior-changes-all", "05-behavior-changes-all"),
    ("/about/versions/17/changes/bg-audio", "06-changes-bg-audio"),
    ("/about/versions/17/changes/ff-restrictions-ignored", "07-changes-ff-restrictions-ignored"),
    ("/about/versions/17/changes/messagequeue", "08-changes-messagequeue"),
    ("/about/versions/17/features/contact-picker", "09-features-contact-picker"),
    ("/about/versions/17/migration", "10-migration"),
    ("/about/versions/17/release-notes", "12-release-notes"),
]

# Anything inside these never reaches the output.
_SKIP_TAGS = {"script", "style", "nav", "footer", "aside", "form", "button", "svg", "noscript"}
_HEADINGS = {"h1": 1, "h2": 2, "h3": 3, "h4": 4, "h5": 5}


class _ArticleToMarkdown(HTMLParser):
    """Turns the `<article>`/`devsite-article-body` subtree into Markdown."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.out: list[str] = []
        self.buf = ""
        self.depth = 0
        self.skip_depth = 0
        self.article_depth: int | None = None
        self.seen_article = False
        self.in_pre = 0
        self.lists: list[str] = []
        self.hrefs: list[str] = []
        self._cells_in_row = 0
        # True when the source had whitespace after the last emitted run, so the next
        # word (or the next inline marker) still needs a separating space. Markdown
        # markers are emitted flush against their content, so the space has to be
        # placed before the marker, not after it.
        self.pending_space = False
        self._suppress_leading = False

    # -- text plumbing
    def _emit(self, text: str) -> None:
        self.out.append(text)

    def _flush(self) -> None:
        text, self.buf = self.buf, ""
        if self.in_pre:
            self._emit(text)
            return
        text = re.sub(r"[ \t\r\f\v]+", " ", text)
        leading = text[:1].isspace() and not self._suppress_leading
        trailing = text[-1:].isspace()
        text = text.strip()
        if not text:
            return
        self._suppress_leading = False
        # A space is needed when the source had one there, not when the previous token
        # happened to be a marker: `**bold** text` and `**bold**, text` both occur.
        if (
            (leading or self.pending_space)
            and self.out
            and not self.out[-1][-1:].isspace()
            and text[0] not in ".,;:)]}"
        ):
            self._emit(" ")
        self._emit(text)
        self.pending_space = trailing

    def _open_marker(self, marker: str) -> None:
        """Start an inline Markdown span: the marker sits flush against its content."""
        self._flush()
        if self.pending_space:
            self._emit(" ")
            self.pending_space = False
        self._emit(marker)
        # The source usually starts the wrapped text with a newline (`<a href="…">\nName</a>`),
        # which must not become a leading space inside the delimiters.
        self._suppress_leading = True

    def _close_marker(self, marker: str) -> None:
        """End an inline span, leaving any trailing space for the text that follows."""
        self._flush()
        self._emit(marker)

    # -- parser callbacks
    def handle_starttag(self, tag, attrs):  # noqa: D401 - HTMLParser API
        attributes = dict(attrs)
        self.depth += 1
        if tag in _SKIP_TAGS:
            self.skip_depth += 1
            return
        if self.skip_depth:
            return
        classes = attributes.get("class") or ""
        if not self.seen_article:
            if tag == "article" or (tag == "div" and "devsite-article-body" in classes):
                self.seen_article = True
                self.article_depth = self.depth
            return

        if tag in _HEADINGS:
            self._flush()
            self._emit("\n\n" + "#" * _HEADINGS[tag] + " ")
        elif tag == "p":
            self._flush()
            self._emit("\n\n")
        elif tag == "li":
            self._flush()
            self._emit("\n" + "  " * max(0, len(self.lists) - 1) + "- ")
        elif tag in ("ul", "ol"):
            self._flush()
            self.lists.append(tag)
        elif tag == "pre":
            self._flush()
            self.in_pre += 1
            self._emit("\n\n```\n")
        elif tag == "br":
            self._emit("\n")
        elif tag == "code" and not self.in_pre:
            self._open_marker("`")
        elif tag in ("strong", "b"):
            self._open_marker("**")
        elif tag == "a":
            self.hrefs.append(attributes.get("href") or "")
            self._open_marker("[")
        elif tag == "tr":
            self._flush()
            self._emit("\n")
            self._cells_in_row = 0
        elif tag in ("td", "th"):
            self._flush()
            self._emit("| " if self._cells_in_row == 0 else " | ")
            self._cells_in_row += 1
        elif tag == "table":
            self._flush()
            self._emit("\n")
        elif tag == "img":
            alt = (attributes.get("alt") or "").strip()
            # The doc site's own generated alt text ("img-alt...") is noise.
            if alt and not alt.startswith("img-alt"):
                self._emit(f"![{alt}]")

    def handle_endtag(self, tag):
        self.depth -= 1
        if tag in _SKIP_TAGS:
            self.skip_depth = max(0, self.skip_depth - 1)
            return
        if self.skip_depth or not self.seen_article:
            return

        if tag in _HEADINGS or tag == "p":
            self._flush()
            self._emit("\n\n")
        elif tag == "li":
            self._flush()
            self._emit("\n")
        elif tag in ("ul", "ol"):
            self._flush()
            if self.lists:
                self.lists.pop()
            self._emit("\n")
        elif tag == "pre":
            self._flush()
            self.in_pre = max(0, self.in_pre - 1)
            self._emit("\n```\n\n")
        elif tag == "code" and not self.in_pre:
            self._close_marker("`")
        elif tag in ("strong", "b"):
            self._close_marker("**")
        elif tag == "a":
            href = self.hrefs.pop() if self.hrefs else ""
            self._close_marker(f"]({href})" if href else "]")
        elif tag in ("td", "th"):
            self._flush()
        elif tag == "tr":
            self._flush()
            self._emit(" |")
        elif tag == "table":
            self._flush()
            self._emit("\n\n")
        elif tag == "div" and self.article_depth == self.depth:
            self.article_depth = None

    def handle_data(self, data):
        if self.skip_depth or not self.seen_article:
            return
        self.buf += data

    def markdown(self) -> str:
        self._flush()
        text = "".join(self.out)
        text = re.sub(r"\n{3,}", "\n\n", text)
        text = re.sub(r"[ \t]+\n", "\n", text)
        # In-page anchors carry no meaning once the nav is gone.
        text = re.sub(r"\]\(#\)", "]", text)
        return text.strip() + "\n"


def convert(html_text: str) -> str:
    parser = _ArticleToMarkdown()
    parser.feed(html_text)
    return parser.markdown()


def fetch(url: str) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": "neurhome-docs-snapshot/1"})
    with urllib.request.urlopen(request, timeout=90) as response:
        charset = response.headers.get_content_charset() or "utf-8"
        return response.read().decode(charset, errors="replace")


def main(argv: list[str] | None = None) -> int:
    default_out = Path(__file__).resolve().parent.parent / "docs" / "android17"
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=default_out, help="output directory")
    args = parser.parse_args(argv)

    args.out.mkdir(parents=True, exist_ok=True)
    failures = 0
    for path, stem in PAGES:
        url = BASE + path
        try:
            body = fetch(url)
        except Exception as error:  # noqa: BLE001 - report and keep going
            print(f"FAIL  {url}: {error}", file=sys.stderr)
            failures += 1
            continue
        text = convert(body)
        # A page that yields almost nothing means the article markup moved; keep
        # the previous snapshot rather than overwriting it with navigation only.
        if len(text) < 500:
            print(f"EMPTY {url}: converted only {len(text)} bytes, not overwritten", file=sys.stderr)
            failures += 1
            continue
        target = args.out / f"{stem}.md"
        target.write_text(f"<!-- source: {url} -->\n\n{text}", encoding="utf-8")
        print(f"{target.name}: {len(text)} bytes")

    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
