"""Shared utilities for defense-equity-wiki operations."""

import os
import re
import yaml
from datetime import date

WIKI_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "wiki")
RAW_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "raw")

REQUIRED_FRONTMATTER = ["title", "type", "sources", "related", "created", "updated", "confidence", "summary"]

PAGE_TYPES = ("concept", "entity", "source", "comparison", "index", "log", "overview")


# ---------------------------------------------------------------------------
# YAML frontmatter parsing
# ---------------------------------------------------------------------------

def parse_frontmatter(text: str) -> tuple[dict, str]:
    """Parse YAML frontmatter from a markdown file.

    Returns (metadata_dict, body_text). If no frontmatter found, returns
    empty dict and full text.
    """
    match = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)", text, re.DOTALL)
    if not match:
        return {}, text
    try:
        metadata = yaml.safe_load(match.group(1)) or {}
    except yaml.YAMLError:
        metadata = {}
    return metadata, match.group(2)


def render_page(metadata: dict, body: str) -> str:
    """Render a wiki page with YAML frontmatter + markdown body."""
    fm = yaml.dump(metadata, default_flow_style=False, sort_keys=False, allow_unicode=True)
    return f"---\n{fm}---\n\n{body}"


# ---------------------------------------------------------------------------
# Slug / filename helpers
# ---------------------------------------------------------------------------

def slugify(text: str) -> str:
    """Convert text to a filename-safe slug."""
    slug = text.lower().strip()
    slug = re.sub(r"[^\w\s-]", "", slug)
    slug = re.sub(r"[\s_]+", "-", slug)
    slug = re.sub(r"-+", "-", slug)
    return slug.strip("-")[:80]


# ---------------------------------------------------------------------------
# Levenshtein distance
# ---------------------------------------------------------------------------

def levenshtein(a: str, b: str) -> int:
    """Compute Levenshtein edit distance between two strings."""
    a, b = a.lower(), b.lower()
    if len(a) < len(b):
        a, b = b, a
    if len(b) == 0:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a):
        curr = [i + 1]
        for j, cb in enumerate(b):
            cost = 0 if ca == cb else 1
            curr.append(min(curr[j] + 1, prev[j + 1] + 1, prev[j] + cost))
        prev = curr
    return prev[-1]


def find_similar_page(title: str, directory: str, threshold: int = 3) -> str | None:
    """Find an existing wiki page with a similar title.

    Returns the file path if a match is found within the Levenshtein
    threshold, else None.
    """
    if not os.path.isdir(directory):
        return None
    for fname in os.listdir(directory):
        if not fname.endswith(".md") or fname.endswith("-template.md"):
            continue
        fpath = os.path.join(directory, fname)
        try:
            with open(fpath, "r") as f:
                meta, _ = parse_frontmatter(f.read())
        except OSError:
            continue
        existing_title = meta.get("title", "")
        if existing_title and levenshtein(title, existing_title) < threshold:
            return fpath
    return None


# ---------------------------------------------------------------------------
# Wiki scanning
# ---------------------------------------------------------------------------

def scan_wiki_pages(wiki_dir: str | None = None) -> list[tuple[str, dict, str]]:
    """Scan all wiki pages.

    Returns list of (path, metadata, body) tuples.
    """
    wiki_dir = wiki_dir or WIKI_DIR
    pages = []
    for root, _dirs, files in os.walk(wiki_dir):
        for fname in sorted(files):
            if not fname.endswith(".md") or fname.endswith("-template.md"):
                continue
            fpath = os.path.join(root, fname)
            try:
                with open(fpath, "r") as f:
                    meta, body = parse_frontmatter(f.read())
            except OSError:
                continue
            pages.append((fpath, meta, body))
    return pages


# ---------------------------------------------------------------------------
# Index regeneration
# ---------------------------------------------------------------------------

def regenerate_index(wiki_dir: str | None = None) -> None:
    """Rebuild wiki/index.md by scanning all wiki pages."""
    wiki_dir = wiki_dir or WIKI_DIR
    pages = scan_wiki_pages(wiki_dir)

    sources = []
    concepts = []
    entities = []
    comparisons = []

    for fpath, meta, _body in pages:
        ptype = meta.get("type", "")
        rel = os.path.relpath(fpath, wiki_dir)
        title = meta.get("title", os.path.basename(fpath))
        summary = meta.get("summary", "")
        entry = f"- [{title}]({rel})" + (f" — {summary}" if summary else "")

        if ptype == "source":
            sources.append(entry)
        elif ptype == "concept":
            concepts.append(entry)
        elif ptype == "entity":
            entities.append(entry)
        elif ptype == "comparison":
            comparisons.append(entry)

    metadata = {
        "title": "Index",
        "type": "index",
        "sources": [],
        "related": ["wiki/overview.md", "wiki/log.md"],
        "created": "2026-04-08",
        "updated": today(),
        "confidence": "high",
        "summary": "Master index of all wiki pages.",
    }

    body_parts = [
        "# Wiki Index\n",
        "## Core Files\n",
        "- [overview.md](overview.md) — Purpose and current state of the wiki",
        "- [log.md](log.md) — Append-only action log",
        "- [index.md](index.md) — This file\n",
        "## Sources\n",
        "\n".join(sources) if sources else "_No sources ingested yet._",
        "\n## Concepts\n",
        "\n".join(concepts) if concepts else "_No concept pages yet._",
        "\n## Entities\n",
        "\n".join(entities) if entities else "_No entity pages yet._",
        "\n## Comparisons\n",
        "\n".join(comparisons) if comparisons else "_No comparison pages yet._",
        "\n## Open Gaps\n",
    ]

    if not sources:
        body_parts.append("- No source material has been ingested. Add files to `raw/` and run `python ingest.py raw/<path>` to begin.")
    else:
        body_parts.append("- _Review the pages above for stubs and missing information._")

    body = "\n".join(body_parts) + "\n"
    index_path = os.path.join(wiki_dir, "index.md")
    with open(index_path, "w") as f:
        f.write(render_page(metadata, body))


# ---------------------------------------------------------------------------
# Log appending
# ---------------------------------------------------------------------------

def append_log(action: str, details: str, wiki_dir: str | None = None) -> None:
    """Append a timestamped entry to wiki/log.md."""
    wiki_dir = wiki_dir or WIKI_DIR
    log_path = os.path.join(wiki_dir, "log.md")

    with open(log_path, "r") as f:
        content = f.read()

    meta, body = parse_frontmatter(content)
    meta["updated"] = today()

    date_header = f"## {today()}"
    entry = f"- **{action}**: {details}"

    if date_header in body:
        body = body.replace(date_header, f"{date_header}\n{entry}", 1)
    else:
        body = body.rstrip() + f"\n\n{date_header}\n\n{entry}\n"

    with open(log_path, "w") as f:
        f.write(render_page(meta, body))


# ---------------------------------------------------------------------------
# Date helper
# ---------------------------------------------------------------------------

def today() -> str:
    """Return today's date as YYYY-MM-DD."""
    return date.today().isoformat()
