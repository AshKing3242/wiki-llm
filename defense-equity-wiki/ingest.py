#!/usr/bin/env python3
"""ingest.py - Ingest a raw file into the defense-equity-wiki knowledge base.

Usage:
    python ingest.py <path-to-raw-file>

Reads a file from raw/, extracts concepts, entities, and comparisons,
creates/updates wiki pages, regenerates the index, and appends to the log.
"""

import os
import re
import sys
from collections import Counter

from wiki_utils import (
    WIKI_DIR,
    RAW_DIR,
    slugify,
    levenshtein,
    find_similar_page,
    parse_frontmatter,
    render_page,
    regenerate_index,
    append_log,
    today,
)

# ---------------------------------------------------------------------------
# Source type classification
# ---------------------------------------------------------------------------

def classify_source_type(path: str) -> str:
    """Classify a raw file based on its path."""
    parts = path.replace("\\", "/").lower()
    if "/annual-reports/" in parts:
        return "annual-report"
    if "/transcripts/" in parts:
        return "transcript"
    if "/sector-notes/" in parts:
        return "sector-note"
    if "/investor-notes/" in parts:
        return "investor-note"
    if "/data/" in parts:
        return "data"
    return "sector-note"


# ---------------------------------------------------------------------------
# Title extraction
# ---------------------------------------------------------------------------

def extract_title(text: str, filename: str) -> str:
    """Extract a title from the text content or fall back to filename."""
    m = re.search(r"^#\s+(.+)$", text, re.MULTILINE)
    if m:
        return m.group(1).strip()
    for line in text.split("\n"):
        line = line.strip()
        if line and len(line) < 120 and not line.endswith("."):
            return line
    name = os.path.splitext(os.path.basename(filename))[0]
    return name.replace("-", " ").replace("_", " ").title()


# ---------------------------------------------------------------------------
# Concept extraction
# ---------------------------------------------------------------------------

DEFINITION_PATTERNS = [
    re.compile(r"([A-Z][\w\s-]{2,30})\s+is\s+(?:a|an|the)\s+(.{10,150}?)[.\n]", re.MULTILINE),
    re.compile(r"([A-Z][\w\s-]{2,30})\s+refers?\s+to\s+(.{10,150}?)[.\n]", re.MULTILINE),
    re.compile(r"([A-Z][\w\s-]{2,30}),?\s+which\s+is\s+(.{10,150}?)[.\n]", re.MULTILINE),
    re.compile(r"([A-Z][\w\s-]{2,30})\s+(?:can be defined|is defined)\s+as\s+(.{10,150}?)[.\n]", re.MULTILINE),
]

CONCEPT_KEYWORDS = {
    "moat", "roce", "return on capital employed", "operating leverage",
    "working capital", "customer concentration", "order book", "order inflow",
    "export optionality", "execution risk", "capital allocation", "cyclicality",
    "government procurement", "ebitda margin", "ebitda", "revenue visibility",
    "capex", "capital intensity", "capital expenditure", "roe", "return on equity",
    "debt to equity", "free cash flow", "fcf", "dividend payout",
    "margin of safety", "intrinsic value", "margin expansion", "pricing power",
    "switching cost", "barriers to entry", "asset turnover",
    "inventory days", "receivable days", "payable days", "cash conversion cycle",
    "operating cash flow", "revenue growth", "pat margin", "net profit margin",
    "gross margin", "book value", "pe ratio", "price to earnings",
    "ev ebitda", "ev/ebitda", "market cap", "enterprise value",
    "revenue mix", "capacity utilization", "backward integration",
    "forward integration", "make in india", "atmanirbhar bharat",
    "defence procurement procedure", "dpp", "defence acquisition procedure", "dap",
    "offset policy", "fdi in defence", "strategic partnership model",
    "buy indian", "buy and make indian", "indigenization", "self-reliance",
    "technology transfer", "tot", "licensed production",
    "design and development", "r&d spend", "defence budget",
    "modernization", "disinvestment", "order book quality",
    "negative working capital", "customer advances", "advances from customers",
    "revenue recognition", "milestone-based",
    "sole supplier", "monopoly", "duopoly",
}


def extract_concepts(text: str) -> list[dict]:
    """Extract candidate concepts from text content.

    Returns list of dicts with keys: name, definition, context.
    """
    concepts = {}
    text_lower = text.lower()

    # 1. Pattern-based definitions
    for pat in DEFINITION_PATTERNS:
        for m in pat.finditer(text):
            name = m.group(1).strip()
            definition = m.group(2).strip()
            if len(name.split()) > 5:
                continue
            key = name.lower()
            if key not in concepts:
                concepts[key] = {
                    "name": name,
                    "definition": definition,
                    "context": text[max(0, m.start() - 100):m.end() + 100],
                }

    # 2. Keyword matching
    for kw in CONCEPT_KEYWORDS:
        if kw in text_lower:
            key = kw
            if key not in concepts:
                idx = text_lower.index(kw)
                context = text[max(0, idx - 150):idx + 150]
                concepts[key] = {
                    "name": kw.title() if len(kw) > 3 else kw.upper(),
                    "definition": "",
                    "context": context,
                }

    # 3. Capitalized multi-word phrases
    cap_phrases = re.findall(r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,3})\b", text)
    phrase_counts = Counter(cap_phrases)
    for phrase, count in phrase_counts.items():
        if count >= 2 and phrase.lower() not in concepts:
            key = phrase.lower()
            skip = {"The", "This", "That", "These", "Those", "However", "For Example",
                    "In This", "We Have", "It Is", "There Are", "Table Of",
                    "Key Facts", "Open Questions", "Key Claims", "Key Differences"}
            if phrase in skip or any(phrase.startswith(s) for s in skip):
                continue
            idx = text.index(phrase)
            context = text[max(0, idx - 150):idx + 150]
            concepts[key] = {
                "name": phrase,
                "definition": "",
                "context": context,
            }

    return list(concepts.values())


# ---------------------------------------------------------------------------
# Entity extraction
# ---------------------------------------------------------------------------

KNOWN_ENTITIES = {
    # Indian Defence PSUs
    "hal", "hindustan aeronautics", "hindustan aeronautics limited",
    "bel", "bharat electronics", "bharat electronics limited",
    "bdl", "bharat dynamics", "bharat dynamics limited",
    "mazagon dock", "mdl", "mazagon dock shipbuilders",
    "grse", "garden reach shipbuilders", "garden reach",
    "cochin shipyard", "cochin shipyard limited",
    "goa shipyard", "goa shipyard limited",
    "beml", "bharat earth movers",
    "munitions india", "yantra india", "troop comforts",
    "gliders india", "armoured vehicles nigam",
    "advanced weapons and equipment india",
    "hindustan shipyard",
    # Private Defence Companies
    "paras defence", "data patterns", "zen technologies",
    "ideaforge", "solar industries", "solarindustries",
    "bharat forge", "kalyani group",
    "l&t defence", "larsen and toubro", "larsen & toubro",
    "tata advanced systems", "tata advanced systems limited", "tasl",
    "adani defence", "adani",
    "mahindra defence", "mahindra",
    "reliance defence",
    "dcx systems", "apollo micro systems", "astra microwave",
    "bel optronic devices",
    "tonbo imaging", "newspace research",
    # Regulators and Bodies
    "ministry of defence", "mod", "drdo", "defence research",
    "ordnance factory board", "ofb",
    "dgqa", "defence innovation organisation", "dio", "idex",
    "sebi", "nse", "bse",
    # Foreign Defence Companies
    "lockheed martin", "boeing", "airbus",
    "rafael", "israel aerospace", "iai",
    "bae systems", "thales", "dassault", "saab",
    "rheinmetall", "general dynamics", "northrop grumman",
    "raytheon", "safran", "thyssen", "thyssenkrupp",
    "mbda", "ge", "general electric",
    # Platforms/Programs
    "tejas", "tejas mk1a", "tejas mk2",
    "amca", "lca", "light combat aircraft",
    "alh dhruv", "lch prachand", "luh",
    "akash", "astra", "brahmos",
    "scorpene", "p75i", "project 17a",
    "dornier 228", "do-228",
    "arjun", "atags",
    # Forces
    "indian air force", "iaf", "indian navy", "indian army",
}

ENTITY_PATTERN = re.compile(
    r"\b([A-Z][a-zA-Z0-9]*(?:[-.\s][A-Z][a-zA-Z0-9]*)*(?:\s+\d+(?:\.\d+)?)?)\b"
)


def _classify_entity_category(entity: str) -> str:
    """Classify an entity into a category."""
    companies = {
        "hal", "hindustan aeronautics", "hindustan aeronautics limited",
        "bel", "bharat electronics", "bharat electronics limited",
        "bdl", "bharat dynamics", "bharat dynamics limited",
        "mazagon dock", "mdl", "mazagon dock shipbuilders",
        "grse", "garden reach shipbuilders", "garden reach",
        "cochin shipyard", "cochin shipyard limited",
        "goa shipyard", "goa shipyard limited",
        "beml", "bharat earth movers",
        "paras defence", "data patterns", "zen technologies",
        "ideaforge", "solar industries", "solarindustries",
        "bharat forge", "kalyani group",
        "dcx systems", "apollo micro systems", "astra microwave",
        "bel optronic devices", "tonbo imaging", "newspace research",
        "hindustan shipyard",
    }
    subsidiaries = {
        "munitions india", "yantra india", "troop comforts",
        "gliders india", "armoured vehicles nigam",
        "advanced weapons and equipment india",
    }
    regulators = {
        "ministry of defence", "mod", "drdo", "defence research",
        "ordnance factory board", "ofb", "dgqa",
        "defence innovation organisation", "dio", "idex",
        "sebi", "nse", "bse",
    }
    competitors = {
        "lockheed martin", "boeing", "airbus",
        "rafael", "israel aerospace", "iai",
        "bae systems", "thales", "dassault", "saab",
        "rheinmetall", "general dynamics", "northrop grumman",
        "raytheon", "safran", "thyssen", "thyssenkrupp",
        "mbda", "ge", "general electric",
        "l&t defence", "larsen and toubro", "larsen & toubro",
        "tata advanced systems", "tata advanced systems limited", "tasl",
        "adani defence", "adani", "mahindra defence", "mahindra",
        "reliance defence",
    }
    customers = {
        "indian air force", "iaf", "indian navy", "indian army",
    }
    if entity in companies:
        return "company"
    if entity in subsidiaries:
        return "subsidiary"
    if entity in regulators:
        return "regulator"
    if entity in competitors:
        return "competitor"
    if entity in customers:
        return "customer"
    return "unknown"


def extract_entities(text: str) -> list[dict]:
    """Extract candidate entities from text.

    Returns list of dicts with keys: name, category, context.
    """
    entities = {}
    text_lower = text.lower()

    # 1. Known entity matching
    for entity in KNOWN_ENTITIES:
        if entity in text_lower:
            key = entity
            if key not in entities:
                idx = text_lower.index(entity)
                context = text[max(0, idx - 150):idx + 150]
                category = _classify_entity_category(entity)
                entities[key] = {
                    "name": entity.title() if " " in entity else entity.upper() if len(entity) <= 4 else entity.title(),
                    "category": category,
                    "context": context,
                }

    # 2. Pattern-based extraction for unknown entities
    for m in ENTITY_PATTERN.finditer(text):
        name = m.group(1).strip()
        if len(name) < 3 or len(name.split()) > 4:
            continue
        key = name.lower()
        skip_words = {"the", "this", "that", "with", "from", "have", "been",
                      "will", "each", "also", "however", "figure", "table",
                      "section", "chapter", "note", "see", "using", "based",
                      "key", "total", "metric", "summary", "overview", "risks"}
        if key in skip_words or key in entities:
            continue
        if text.count(name) >= 3:
            context = text[max(0, m.start() - 100):m.end() + 100]
            entities[key] = {
                "name": name,
                "category": "unknown",
                "context": context,
            }

    return list(entities.values())


# ---------------------------------------------------------------------------
# Comparison detection
# ---------------------------------------------------------------------------

COMPARISON_PATTERNS = [
    re.compile(r"([\w][\w-]*(?:\s[\w-]+){0,3})\s+vs\.?\s+([\w][\w-]*(?:\s[\w-]+){0,3})", re.IGNORECASE),
    re.compile(r"([\w][\w-]*(?:\s[\w-]+){0,3})\s+versus\s+([\w][\w-]*(?:\s[\w-]+){0,3})", re.IGNORECASE),
    re.compile(r"compar(?:e|ing|ison)\s+(?:of\s+)?([\w][\w-]*(?:\s[\w-]+){0,3})\s+(?:and|with|to)\s+([\w][\w-]*(?:\s[\w-]+){0,3})", re.IGNORECASE),
    re.compile(r"([\w][\w-]*(?:\s[\w-]+){0,3})\s+compared\s+to\s+([\w][\w-]*(?:\s[\w-]+){0,3})", re.IGNORECASE),
    re.compile(r"unlike\s+([\w][\w-]*(?:\s[\w-]+){0,3}),\s+([\w][\w-]*(?:\s[\w-]+){0,3})", re.IGNORECASE),
    re.compile(r"difference(?:s)?\s+between\s+([\w][\w-]*(?:\s[\w-]+){0,3})\s+and\s+([\w][\w-]*(?:\s[\w-]+){0,3})", re.IGNORECASE),
]

_COMPARISON_NOISE = {
    "the", "a", "an", "is", "are", "was", "were", "be", "been", "being",
    "of", "in", "on", "at", "to", "for", "with", "from", "by", "as",
    "it", "its", "this", "that", "one", "most", "more", "also", "not",
    "model", "weights", "directly", "modifies", "common",
}


def _clean_comparison_name(name: str) -> str:
    """Strip noise words from a captured comparison name."""
    words = name.split()
    while words and words[0].lower() in _COMPARISON_NOISE:
        words.pop(0)
    while words and words[-1].lower() in _COMPARISON_NOISE:
        words.pop()
    return " ".join(words)


def detect_comparisons(text: str, concepts: list[dict], entities: list[dict]) -> list[dict]:
    """Detect comparisons between entities or concepts.

    Returns list of dicts with keys: entity_a, entity_b, context.
    """
    comparisons = []
    seen = set()
    for pat in COMPARISON_PATTERNS:
        for m in pat.finditer(text):
            a = _clean_comparison_name(m.group(1).strip())
            b = _clean_comparison_name(m.group(2).strip())
            a = re.sub(r"[,;:.\s]+$", "", a)
            b = re.sub(r"[,;:.\s]+$", "", b)
            if len(a) < 2 or len(b) < 2:
                continue
            if len(a.split()) > 4 or len(b.split()) > 4:
                continue
            pair = tuple(sorted([a.lower(), b.lower()]))
            if pair in seen:
                continue
            seen.add(pair)
            context = text[max(0, m.start() - 200):m.end() + 200]
            comparisons.append({
                "entity_a": a,
                "entity_b": b,
                "context": context,
            })

    return comparisons


# ---------------------------------------------------------------------------
# Page creation / update
# ---------------------------------------------------------------------------

def create_or_update_source_page(
    raw_path: str, title: str, source_type: str, text: str, concepts: list, entities: list
) -> str:
    """Create or update a source page in wiki/sources/. Returns the page path."""
    sources_dir = os.path.join(WIKI_DIR, "sources")
    os.makedirs(sources_dir, exist_ok=True)

    slug = slugify(title)
    existing = find_similar_page(title, sources_dir, threshold=3)

    if existing:
        filepath = existing
        with open(filepath, "r") as f:
            meta, body = parse_frontmatter(f.read())
        meta["updated"] = today()
        if raw_path not in meta.get("sources", []):
            meta.setdefault("sources", []).append(raw_path)
        print(f"  Updated source: {filepath}")
    else:
        filepath = os.path.join(sources_dir, f"{slug}.md")
        sentences = re.split(r"(?<=[.!?])\s+", text.strip())
        summary_text = " ".join(sentences[:3])
        if len(summary_text) > 200:
            summary_text = summary_text[:197] + "..."

        claim_patterns = re.compile(
            r"(?:^|\n)(.{20,200}?(?:show(?:s|ed)|demonstrate|prove|found|achieve|outperform|enable|introduce|propose|report|grew|improved|expanded|increased|stood at|reached).{0,100}?)[.\n]",
            re.IGNORECASE,
        )
        claims = [m.group(1).strip() for m in claim_patterns.finditer(text)][:5]

        concept_names = [c["name"] for c in concepts]
        entity_names = [e["name"] for e in entities]

        meta = {
            "title": title,
            "type": "source",
            "url": "",
            "date": "",
            "author": "",
            "sources": [raw_path],
            "related": [],
            "created": today(),
            "updated": today(),
            "confidence": 0.7,
            "summary": summary_text[:120] if summary_text else f"Source file: {raw_path}",
            "key_claims": claims,
            "tags": list(set(
                [source_type]
                + [c["name"].lower() for c in concepts[:5]]
            )),
        }

        body_lines = [
            f"# {title}\n",
            "## Metadata\n",
            f"- **File:** `{raw_path}`",
            f"- **Type:** {source_type}",
            "- **Authors:** _unknown_",
            "- **Date:** _unknown_",
            "- **URL:** _none_\n",
            "## Summary\n",
            summary_text + "\n" if summary_text else "_No summary extracted._\n",
            "## Key Claims\n",
        ]
        if claims:
            for i, claim in enumerate(claims, 1):
                body_lines.append(f"{i}. {claim}")
        else:
            body_lines.append("_No key claims extracted._")

        body_lines.extend([
            "\n## Concepts Referenced\n",
            "\n".join(f"- {name}" for name in concept_names) if concept_names else "- _none_",
            "\n## Entities Referenced\n",
            "\n".join(f"- {name}" for name in entity_names) if entity_names else "- _none_",
            "\n## Open Questions\n",
            "- _Review this source page for accuracy and completeness._",
            "",
        ])

        body = "\n".join(body_lines)
        print(f"  Created source: {filepath}")

    with open(filepath, "w") as f:
        f.write(render_page(meta, body))
    return filepath


def create_or_update_concept_page(concept: dict, raw_path: str) -> str | None:
    """Create or update a concept page. Returns the page path."""
    concepts_dir = os.path.join(WIKI_DIR, "concepts")
    os.makedirs(concepts_dir, exist_ok=True)

    name = concept["name"]
    definition = concept.get("definition", "")
    context = concept.get("context", "")
    slug = slugify(name)

    if not slug:
        return None

    existing = find_similar_page(name, concepts_dir, threshold=3)

    if existing:
        filepath = existing
        with open(filepath, "r") as f:
            meta, body = parse_frontmatter(f.read())
        meta["updated"] = today()
        if raw_path not in meta.get("sources", []):
            meta.setdefault("sources", []).append(raw_path)
        if definition and "_Needs definition._" in body:
            body = body.replace("_Needs definition._", definition)
        print(f"  Updated concept: {filepath}")
    else:
        filepath = os.path.join(concepts_dir, f"{slug}.md")
        meta = {
            "title": name,
            "type": "concept",
            "sources": [raw_path],
            "related": [],
            "created": today(),
            "updated": today(),
            "confidence": 0.5,
            "summary": definition[:120] if definition else f"Concept: {name}",
            "definition": definition,
            "related_concepts": [],
        }

        ctx_snippet = context[:300] if context else "_No context extracted._"
        rp = raw_path

        body = (
            f"# {name}\n"
            "\n"
            "## Definition\n"
            "\n"
            f"{definition if definition else '_Needs definition._'}\n"
            "\n"
            "## How It Works\n"
            "\n"
            "_Extract from source context:_\n"
            "\n"
            f"> {ctx_snippet}\n"
            "\n"
            "## Why It Matters\n"
            "\n"
            "_Significance for defense-sector equity research._\n"
            "\n"
            "## Variants and Related Ideas\n"
            "\n"
            "- _To be filled._\n"
            "\n"
            "## Known Limitations\n"
            "\n"
            "- _To be filled._\n"
            "\n"
            "## Sources\n"
            "\n"
            f"- `{rp}`\n"
            "\n"
            "## Open Questions\n"
            "\n"
            "- _Review this concept page for accuracy._\n"
        )
        print(f"  Created concept: {filepath}")

    with open(filepath, "w") as f:
        f.write(render_page(meta, body))
    return filepath


def create_or_update_entity_page(entity: dict, raw_path: str) -> str | None:
    """Create or update an entity page. Returns the page path."""
    entities_dir = os.path.join(WIKI_DIR, "entities")
    os.makedirs(entities_dir, exist_ok=True)

    name = entity["name"]
    category = entity.get("category", "unknown")
    context = entity.get("context", "")
    slug = slugify(name)

    if not slug:
        return None

    existing = find_similar_page(name, entities_dir, threshold=3)

    if existing:
        filepath = existing
        with open(filepath, "r") as f:
            meta, body = parse_frontmatter(f.read())
        meta["updated"] = today()
        if raw_path not in meta.get("sources", []):
            meta.setdefault("sources", []).append(raw_path)
        print(f"  Updated entity: {filepath}")
    else:
        filepath = os.path.join(entities_dir, f"{slug}.md")
        meta = {
            "title": name,
            "type": "entity",
            "category": category,
            "sources": [raw_path],
            "related": [],
            "created": today(),
            "updated": today(),
            "confidence": 0.5,
            "summary": f"{name} ({category})",
            "key_facts": [],
            "relationships": [],
        }

        ctx_snippet = context[:300] if context else "_No context extracted._"
        rp = raw_path

        body = (
            f"# {name}\n"
            "\n"
            "## Overview\n"
            "\n"
            f"{name} is a {category} in the Indian defense sector.\n"
            "\n"
            f"> {ctx_snippet}\n"
            "\n"
            "## Key Facts\n"
            "\n"
            f"- **Category:** {category}\n"
            "- **Sector:** _to be filled_\n"
            "- **Notable for:** _to be filled_\n"
            "\n"
            "## Significance\n"
            "\n"
            f"_Why {name} matters in defense-sector equity research._\n"
            "\n"
            "## Timeline\n"
            "\n"
            "| Date | Event |\n"
            "|------|-------|\n"
            "| _unknown_ | First mentioned in source |\n"
            "\n"
            "## Relationships\n"
            "\n"
            "- _To be filled._\n"
            "\n"
            "## Sources\n"
            "\n"
            f"- `{rp}`\n"
            "\n"
            "## Open Questions\n"
            "\n"
            "- _Review this entity page for accuracy._\n"
        )
        print(f"  Created entity: {filepath}")

    with open(filepath, "w") as f:
        f.write(render_page(meta, body))
    return filepath


def create_or_update_comparison_page(comparison: dict, raw_path: str) -> str | None:
    """Create or update a comparison page. Returns the page path."""
    comparisons_dir = os.path.join(WIKI_DIR, "comparisons")
    os.makedirs(comparisons_dir, exist_ok=True)

    a = comparison["entity_a"]
    b = comparison["entity_b"]
    title = f"{a} vs {b}"
    context = comparison.get("context", "")
    slug = slugify(title)

    if not slug:
        return None

    existing = find_similar_page(title, comparisons_dir, threshold=5)
    if not existing:
        alt_title = f"{b} vs {a}"
        existing = find_similar_page(alt_title, comparisons_dir, threshold=5)

    if existing:
        filepath = existing
        with open(filepath, "r") as f:
            meta, body = parse_frontmatter(f.read())
        meta["updated"] = today()
        if raw_path not in meta.get("sources", []):
            meta.setdefault("sources", []).append(raw_path)
        print(f"  Updated comparison: {filepath}")
    else:
        filepath = os.path.join(comparisons_dir, f"{slug}.md")
        meta = {
            "title": title,
            "type": "comparison",
            "entities": [a, b],
            "sources": [raw_path],
            "related": [],
            "created": today(),
            "updated": today(),
            "confidence": 0.4,
            "summary": f"Comparison of {a} and {b}",
            "differences": [],
            "similarities": [],
        }

        ctx_snippet = context[:400] if context else "_No comparison context extracted._"
        rp = raw_path
        sep_a = "-" * max(len(a), 5)
        sep_b = "-" * max(len(b), 5)

        body = (
            f"# {a} vs {b}\n"
            "\n"
            "## Overview\n"
            "\n"
            f"Comparison between {a} and {b}.\n"
            "\n"
            f"> {ctx_snippet}\n"
            "\n"
            "## Comparison Table\n"
            "\n"
            f"| Dimension | {a} | {b} |\n"
            f"|-----------|{sep_a}--|{sep_b}--|\n"
            "| Business Model | _tbd_ | _tbd_ |\n"
            "| EBITDA Margin | _tbd_ | _tbd_ |\n"
            "| ROCE | _tbd_ | _tbd_ |\n"
            "| Order Book / Revenue | _tbd_ | _tbd_ |\n"
            "| Working Capital Days | _tbd_ | _tbd_ |\n"
            "| Capital Intensity | _tbd_ | _tbd_ |\n"
            "| Export Revenue % | _tbd_ | _tbd_ |\n"
            "| Customer Concentration | _tbd_ | _tbd_ |\n"
            "| Valuation (P/E) | _tbd_ | _tbd_ |\n"
            "\n"
            "## Key Differences\n"
            "\n"
            "1. _To be filled from source material._\n"
            "\n"
            "## Key Similarities\n"
            "\n"
            "1. _To be filled from source material._\n"
            "\n"
            "## Investment Implications\n"
            "\n"
            f"- **Prefer {a} when:** _tbd_\n"
            f"- **Prefer {b} when:** _tbd_\n"
            "\n"
            "## Sources\n"
            "\n"
            f"- `{rp}`\n"
            "\n"
            "## Open Questions\n"
            "\n"
            "- _Review this comparison for accuracy and completeness._\n"
        )
        print(f"  Created comparison: {filepath}")

    with open(filepath, "w") as f:
        f.write(render_page(meta, body))
    return filepath


# ---------------------------------------------------------------------------
# Main ingest flow
# ---------------------------------------------------------------------------

def ingest(path: str) -> None:
    """Ingest a raw file into the wiki."""
    if not os.path.isabs(path):
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), path)

    if not os.path.exists(path):
        print(f"Error: file not found: {path}")
        sys.exit(1)

    abs_raw = os.path.abspath(RAW_DIR)
    abs_path = os.path.abspath(path)
    if not abs_path.startswith(abs_raw):
        print(f"Error: path must be under raw/: {path}")
        sys.exit(1)

    repo_root = os.path.dirname(os.path.abspath(__file__))
    raw_path = os.path.relpath(abs_path, repo_root)

    print(f"Ingesting: {raw_path}")

    try:
        with open(abs_path, "r", errors="replace") as f:
            text = f.read()
    except OSError as e:
        print(f"Error reading file: {e}")
        sys.exit(1)

    if not text.strip():
        print("Warning: file is empty")
        text = f"Empty file: {raw_path}"

    source_type = classify_source_type(raw_path)
    print(f"  Source type: {source_type}")

    title = extract_title(text, os.path.basename(abs_path))
    print(f"  Title: {title}")

    concepts = extract_concepts(text)
    print(f"  Concepts found: {len(concepts)}")
    for c in concepts[:10]:
        print(f"    - {c['name']}")

    entities = extract_entities(text)
    print(f"  Entities found: {len(entities)}")
    for e in entities[:10]:
        print(f"    - {e['name']} ({e['category']})")

    comparisons = detect_comparisons(text, concepts, entities)
    print(f"  Comparisons found: {len(comparisons)}")
    for comp in comparisons:
        print(f"    - {comp['entity_a']} vs {comp['entity_b']}")

    created_pages = []

    src_page = create_or_update_source_page(raw_path, title, source_type, text, concepts, entities)
    created_pages.append(src_page)

    for concept in concepts[:15]:
        page = create_or_update_concept_page(concept, raw_path)
        if page:
            created_pages.append(page)

    for entity in entities[:15]:
        page = create_or_update_entity_page(entity, raw_path)
        if page:
            created_pages.append(page)

    for comp in comparisons[:5]:
        page = create_or_update_comparison_page(comp, raw_path)
        if page:
            created_pages.append(page)

    regenerate_index()
    print("  Regenerated wiki/index.md")

    page_count = len(created_pages)
    details = (
        f"Ingested `{raw_path}` ({source_type}). "
        f"Created/updated {page_count} pages: "
        f"{len(concepts[:15])} concepts, {len(entities[:15])} entities, "
        f"{len(comparisons[:5])} comparisons, 1 source."
    )
    append_log("ingest", details)
    print("  Appended to wiki/log.md")

    print(f"\nDone. {page_count} pages created/updated.")


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python ingest.py <path-to-raw-file>")
        print("  path must be under raw/")
        sys.exit(1)
    ingest(sys.argv[1])
