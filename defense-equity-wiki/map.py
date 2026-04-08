#!/usr/bin/env python3
"""map.py - Generate a topic map of the defense-equity-wiki.

Usage:
    python map.py

Clusters concepts by theme, lists knowledge gaps, cross-references,
orphans, and outputs the result to wiki/map.md and stdout.
"""

import os
import re
import sys

from wiki_utils import (
    WIKI_DIR,
    scan_wiki_pages,
    parse_frontmatter,
    render_page,
    append_log,
    today,
)

# ---------------------------------------------------------------------------
# Theme clusters (keyword -> theme)
# ---------------------------------------------------------------------------

THEME_KEYWORDS = {
    "profitability": ["roce", "return on capital", "roe", "return on equity", "ebitda margin",
                      "pat margin", "net profit margin", "gross margin", "margin expansion",
                      "operating leverage", "pricing power", "asset turnover"],
    "order-book": ["order book", "order inflow", "revenue visibility", "order backlog",
                   "book to bill", "order pipeline", "executable order book"],
    "capital-allocation": ["capital allocation", "capex", "capital expenditure", "r&d spend",
                           "dividend payout", "buyback", "capacity expansion", "reinvestment",
                           "free cash flow", "fcf"],
    "working-capital": ["working capital", "receivable days", "payable days", "inventory days",
                        "cash conversion cycle", "operating cash flow", "debtor days",
                        "creditor days", "advances from customers"],
    "valuation": ["pe ratio", "price to earnings", "ev ebitda", "market cap",
                  "enterprise value", "book value", "intrinsic value", "margin of safety",
                  "dcf", "earnings yield", "dividend yield"],
    "moat": ["moat", "barriers to entry", "switching cost", "competitive advantage",
             "monopoly", "duopoly", "sole supplier", "oligopoly", "licensed production",
             "design authority"],
    "government-policy": ["defence budget", "dap", "dpp", "make in india", "atmanirbhar",
                          "buy indian", "buy and make", "offset policy", "fdi in defence",
                          "strategic partnership", "indigenization", "self-reliance"],
    "exports": ["export", "export optionality", "international order", "friendly nation",
                "line of credit", "defence export", "global tender"],
    "execution": ["execution risk", "delay", "delivery schedule", "project overrun",
                  "commissioning", "handover", "sea trial", "flight test", "acceptance"],
    "ownership": ["promoter", "government holding", "psu", "dpsu", "miniratna", "navratna",
                  "maharatna", "disinvestment", "ipo", "stake sale", "fdi"],
    "platforms": ["fighter", "helicopter", "submarine", "frigate", "corvette", "destroyer",
                  "missile", "radar", "ew system", "bmp", "tank", "uav", "drone",
                  "torpedo", "sonar", "avionics", "engine", "ammunition"],
    "competition": ["competitor", "private sector", "joint venture", "jv", "technology transfer",
                    "tot", "collaboration", "consortium", "teaming", "offset partner"],
}


def classify_theme(title: str, body: str) -> str:
    """Classify a page into a theme based on keyword matching."""
    text = f"{title} {body}".lower()
    scores = {}
    for theme, keywords in THEME_KEYWORDS.items():
        score = sum(1 for kw in keywords if kw in text)
        if score > 0:
            scores[theme] = score
    if scores:
        return max(scores, key=scores.get)
    return "other"


# ---------------------------------------------------------------------------
# Map generation
# ---------------------------------------------------------------------------

def generate_map() -> str:
    """Generate a topic map from all wiki pages."""
    pages = scan_wiki_pages()

    # Categorize pages
    by_type: dict[str, list[tuple[str, dict, str]]] = {}
    for fpath, meta, body in pages:
        ptype = meta.get("type", "unknown")
        by_type.setdefault(ptype, []).append((fpath, meta, body))

    # Cluster concepts by theme
    concept_themes: dict[str, list[tuple[str, dict]]] = {}
    for fpath, meta, body in by_type.get("concept", []):
        title = meta.get("title", "")
        theme = classify_theme(title, body)
        concept_themes.setdefault(theme, []).append((fpath, meta))

    # Cluster entities by category
    entity_categories: dict[str, list[tuple[str, dict]]] = {}
    for fpath, meta, body in by_type.get("entity", []):
        category = meta.get("category", "unknown")
        entity_categories.setdefault(category, []).append((fpath, meta))

    # Find cross-references
    cross_refs = []
    for fpath, meta, body in pages:
        rel = os.path.relpath(fpath, WIKI_DIR)
        for link_match in re.finditer(r"\[.*?\]\((.*?\.md)\)", body):
            target = link_match.group(1)
            cross_refs.append((rel, target))
        for related in meta.get("related", []):
            related_clean = related.replace("wiki/", "", 1) if related.startswith("wiki/") else related
            cross_refs.append((rel, related_clean))

    # Find orphans (no incoming links)
    all_targets = {ref[1] for ref in cross_refs}
    core = {"index.md", "log.md", "overview.md", "map.md"}
    orphans = []
    for fpath, meta, _body in pages:
        rel = os.path.relpath(fpath, WIKI_DIR)
        ptype = meta.get("type", "")
        if rel in core or ptype in ("index", "log", "overview"):
            continue
        if rel not in all_targets:
            orphans.append((rel, meta.get("title", "")))

    # Find stubs (very short body)
    stubs = []
    for fpath, meta, body in pages:
        ptype = meta.get("type", "")
        if ptype in ("index", "log", "overview"):
            continue
        if len(body.strip()) < 200:
            stubs.append((os.path.relpath(fpath, WIKI_DIR), meta.get("title", "")))

    # Identify knowledge gaps
    covered_themes = set(concept_themes.keys())
    all_themes = set(THEME_KEYWORDS.keys())
    missing_themes = all_themes - covered_themes

    # Build output
    lines = ["# Topic Map\n"]

    # Summary
    n_concepts = len(by_type.get("concept", []))
    n_entities = len(by_type.get("entity", []))
    n_sources = len(by_type.get("source", []))
    n_comparisons = len(by_type.get("comparison", []))
    lines.append("## Summary\n")
    lines.append(f"| Type | Count |")
    lines.append(f"|------|-------|")
    lines.append(f"| Sources | {n_sources} |")
    lines.append(f"| Concepts | {n_concepts} |")
    lines.append(f"| Entities | {n_entities} |")
    lines.append(f"| Comparisons | {n_comparisons} |")
    lines.append(f"| **Total** | **{n_sources + n_concepts + n_entities + n_comparisons}** |")
    lines.append("")

    # Concepts by theme
    lines.append("## Concepts by Theme\n")
    if concept_themes:
        for theme in sorted(concept_themes.keys()):
            entries = concept_themes[theme]
            lines.append(f"### {theme.replace('-', ' ').title()} ({len(entries)})\n")
            for fpath, meta in entries:
                rel = os.path.relpath(fpath, WIKI_DIR)
                title = meta.get("title", "")
                confidence = meta.get("confidence", "?")
                lines.append(f"- [{title}]({rel}) (confidence: {confidence})")
            lines.append("")
    else:
        lines.append("_No concepts yet._\n")

    # Entities by category
    lines.append("## Entities by Category\n")
    if entity_categories:
        for category in sorted(entity_categories.keys()):
            entries = entity_categories[category]
            lines.append(f"### {category.title()} ({len(entries)})\n")
            for fpath, meta in entries:
                rel = os.path.relpath(fpath, WIKI_DIR)
                title = meta.get("title", "")
                lines.append(f"- [{title}]({rel})")
            lines.append("")
    else:
        lines.append("_No entities yet._\n")

    # Comparisons
    lines.append("## Comparisons\n")
    comparisons = by_type.get("comparison", [])
    if comparisons:
        for fpath, meta, _body in comparisons:
            rel = os.path.relpath(fpath, WIKI_DIR)
            title = meta.get("title", "")
            lines.append(f"- [{title}]({rel})")
        lines.append("")
    else:
        lines.append("_No comparisons yet._\n")

    # Cross-references
    lines.append("## Cross-References\n")
    if cross_refs:
        seen = set()
        count = 0
        for src, tgt in sorted(cross_refs):
            pair = (src, tgt)
            if pair not in seen and count < 30:
                lines.append(f"- {src} -> {tgt}")
                seen.add(pair)
                count += 1
        if len(cross_refs) > 30:
            lines.append(f"- _...and {len(cross_refs) - 30} more_")
        lines.append("")
    else:
        lines.append("_No cross-references found._\n")

    # Orphans
    lines.append("## Orphan Pages (no incoming links)\n")
    if orphans:
        for rel, title in orphans:
            lines.append(f"- [{title}]({rel})")
        lines.append("")
    else:
        lines.append("_No orphan pages._\n")

    # Stubs
    lines.append("## Stub Pages (minimal content)\n")
    if stubs:
        for rel, title in stubs:
            lines.append(f"- [{title}]({rel})")
        lines.append("")
    else:
        lines.append("_No stub pages._\n")

    # Knowledge gaps
    lines.append("## Knowledge Gaps\n")
    if missing_themes:
        lines.append("Themes with no concept pages yet:\n")
        for theme in sorted(missing_themes):
            example_kw = ", ".join(THEME_KEYWORDS[theme][:3])
            lines.append(f"- **{theme.replace('-', ' ').title()}** (e.g., {example_kw})")
        lines.append("")
    else:
        lines.append("_All major themes have at least one concept page._\n")

    # Suggestions
    lines.append("## Suggestions\n")
    suggestions = []
    if orphans:
        suggestions.append(f"- Link {len(orphans)} orphan page(s) from related pages or index")
    if stubs:
        suggestions.append(f"- Flesh out {len(stubs)} stub page(s) with more content")
    if missing_themes:
        suggestions.append(f"- Ingest sources covering: {', '.join(sorted(missing_themes))}")
    if n_comparisons == 0 and n_entities >= 2:
        suggestions.append("- Create comparison pages between related defense companies")
    if not suggestions:
        suggestions.append("- _Wiki is in good shape!_")
    lines.extend(suggestions)
    lines.append("")

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

def run_map() -> None:
    """Generate and save the topic map."""
    print("Generating topic map...\n")

    content = generate_map()

    # Write to wiki/map.md
    metadata = {
        "title": "Topic Map",
        "type": "overview",
        "sources": [],
        "related": ["wiki/index.md"],
        "created": today(),
        "updated": today(),
        "confidence": "high",
        "summary": "Auto-generated topic map of all wiki pages.",
    }
    map_path = os.path.join(WIKI_DIR, "map.md")
    with open(map_path, "w") as f:
        f.write(render_page(metadata, content))

    print(content)
    print(f"\nSaved to {map_path}")

    # Log
    pages = scan_wiki_pages()
    append_log("map", f"Generated topic map. {len(pages)} total pages in wiki.")


if __name__ == "__main__":
    run_map()
