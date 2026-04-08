#!/usr/bin/env python3
"""lint.py - Validate wiki pages for structural issues.

Usage:
    python lint.py [--fix]

Checks frontmatter, duplicate titles, orphan pages, broken links,
and index coverage. Reports issues and optionally auto-fixes what it can.
"""

import os
import re
import sys

from wiki_utils import (
    WIKI_DIR,
    RAW_DIR,
    REQUIRED_FRONTMATTER,
    scan_wiki_pages,
    parse_frontmatter,
    levenshtein,
    regenerate_index,
    append_log,
)

# ---------------------------------------------------------------------------
# Checks
# ---------------------------------------------------------------------------


def check_frontmatter(pages: list[tuple[str, dict, str]]) -> list[str]:
    """Check every page for valid YAML frontmatter with required fields."""
    issues = []
    for fpath, meta, _body in pages:
        rel = os.path.relpath(fpath, WIKI_DIR)
        if not meta:
            issues.append(f"[frontmatter] {rel}: no YAML frontmatter found")
            continue
        for field in REQUIRED_FRONTMATTER:
            if field not in meta:
                issues.append(f"[frontmatter] {rel}: missing field '{field}'")
        # Type check
        ptype = meta.get("type", "")
        if ptype and ptype not in (
            "concept", "entity", "source", "comparison",
            "index", "log", "overview",
        ):
            issues.append(f"[frontmatter] {rel}: unknown type '{ptype}'")
        # Confidence check
        conf = meta.get("confidence")
        if conf is not None:
            if isinstance(conf, str) and conf not in ("high", "medium", "low", "speculative"):
                issues.append(f"[frontmatter] {rel}: invalid confidence '{conf}'")
            elif isinstance(conf, (int, float)) and not (0 <= conf <= 1):
                issues.append(f"[frontmatter] {rel}: confidence {conf} out of range [0, 1]")
    return issues


def check_duplicates(pages: list[tuple[str, dict, str]]) -> list[str]:
    """Check for duplicate or near-duplicate titles within the same type."""
    issues = []
    by_type: dict[str, list[tuple[str, str]]] = {}

    for fpath, meta, _body in pages:
        ptype = meta.get("type", "unknown")
        title = meta.get("title", "")
        if title and ptype in ("concept", "entity", "source", "comparison"):
            by_type.setdefault(ptype, []).append((fpath, title))

    for ptype, entries in by_type.items():
        for i, (path_a, title_a) in enumerate(entries):
            for path_b, title_b in entries[i + 1:]:
                dist = levenshtein(title_a, title_b)
                if dist == 0:
                    issues.append(
                        f"[duplicate] Exact duplicate title '{title_a}': "
                        f"{os.path.relpath(path_a, WIKI_DIR)} and "
                        f"{os.path.relpath(path_b, WIKI_DIR)}"
                    )
                elif dist < 3:
                    issues.append(
                        f"[near-dup] Similar titles (dist={dist}): "
                        f"'{title_a}' ({os.path.relpath(path_a, WIKI_DIR)}) vs "
                        f"'{title_b}' ({os.path.relpath(path_b, WIKI_DIR)})"
                    )
    return issues


def check_orphans(pages: list[tuple[str, dict, str]]) -> list[str]:
    """Find pages with no incoming links from other pages."""
    issues = []

    # Build set of all page relative paths
    page_paths = set()
    for fpath, _meta, _body in pages:
        page_paths.add(os.path.relpath(fpath, WIKI_DIR))

    # Build set of all referenced paths
    referenced = set()
    for _fpath, meta, body in pages:
        # Check related field
        for rel in meta.get("related", []):
            # Normalize: strip wiki/ prefix if present
            rel_clean = rel.replace("wiki/", "", 1) if rel.startswith("wiki/") else rel
            referenced.add(rel_clean)
        # Check markdown links in body
        for m in re.finditer(r"\[.*?\]\((.*?)\)", body):
            link = m.group(1)
            if not link.startswith("http") and link.endswith(".md"):
                referenced.add(link)

    # Find orphans (excluding core files)
    core = {"index.md", "log.md", "overview.md"}
    for fpath, meta, _body in pages:
        rel = os.path.relpath(fpath, WIKI_DIR)
        ptype = meta.get("type", "")
        if rel in core or ptype in ("index", "log", "overview"):
            continue
        if rel not in referenced:
            issues.append(f"[orphan] {rel}: no incoming links from other pages")

    return issues


def check_source_links(pages: list[tuple[str, dict, str]]) -> list[str]:
    """Verify that source paths in frontmatter exist in raw/ or are valid URLs."""
    issues = []
    repo_root = os.path.dirname(os.path.abspath(__file__))

    for fpath, meta, _body in pages:
        rel = os.path.relpath(fpath, WIKI_DIR)
        for source in meta.get("sources", []):
            if not source:
                continue
            if source.startswith("http://") or source.startswith("https://"):
                continue  # URL - skip filesystem check
            # Check if it exists relative to repo root
            abs_source = os.path.join(repo_root, source)
            if not os.path.exists(abs_source):
                issues.append(f"[broken-source] {rel}: source path not found: {source}")

    return issues


def check_index_coverage(pages: list[tuple[str, dict, str]]) -> list[str]:
    """Check that wiki/index.md lists every wiki page."""
    issues = []

    # Read index
    index_path = os.path.join(WIKI_DIR, "index.md")
    if not os.path.exists(index_path):
        return ["[index] wiki/index.md not found"]

    with open(index_path, "r") as f:
        index_content = f.read()

    # Check each non-core page is mentioned in the index
    core_types = {"index", "log", "overview"}
    for fpath, meta, _body in pages:
        ptype = meta.get("type", "")
        if ptype in core_types:
            continue
        rel = os.path.relpath(fpath, WIKI_DIR)
        title = meta.get("title", "")
        # Check if either the path or title appears in the index
        if rel not in index_content and title not in index_content:
            issues.append(f"[index-gap] {rel} ('{title}') not listed in index.md")

    return issues


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def lint(fix: bool = False) -> list[str]:
    """Run all lint checks. Returns list of issues."""
    print("Linting wiki...\n")
    pages = scan_wiki_pages()
    print(f"Found {len(pages)} wiki pages.\n")

    all_issues = []

    # Run checks
    checks = [
        ("Frontmatter", check_frontmatter),
        ("Duplicates", check_duplicates),
        ("Orphan pages", check_orphans),
        ("Source links", check_source_links),
        ("Index coverage", check_index_coverage),
    ]

    for name, check_fn in checks:
        issues = check_fn(pages)
        if issues:
            print(f"--- {name} ({len(issues)} issues) ---")
            for issue in issues:
                print(f"  {issue}")
            print()
        else:
            print(f"--- {name}: OK ---")
        all_issues.extend(issues)

    # Auto-fix: regenerate index if there are index gaps
    if fix:
        index_issues = [i for i in all_issues if i.startswith("[index-gap]")]
        if index_issues:
            print("Auto-fixing: regenerating index.md...")
            regenerate_index()
            print("  Done.\n")

    # Summary
    print(f"\nTotal issues: {len(all_issues)}")
    if all_issues:
        print("Run with --fix to auto-fix what can be fixed.")

    # Log
    append_log("lint", f"Ran lint check. Found {len(all_issues)} issues across {len(pages)} pages.")

    return all_issues


if __name__ == "__main__":
    fix_mode = "--fix" in sys.argv
    issues = lint(fix=fix_mode)
    sys.exit(1 if issues else 0)
