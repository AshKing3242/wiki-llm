#!/usr/bin/env python3
"""query.py - Search the wiki and synthesize answers from existing pages.

Usage:
    python query.py "What are the tradeoffs between RAG and fine-tuning?"

Searches wiki pages using TF-IDF keyword matching, ranks results,
and synthesizes an answer with citations.
"""

import math
import os
import re
import sys
from collections import Counter

from wiki_utils import (
    WIKI_DIR,
    scan_wiki_pages,
    parse_frontmatter,
    append_log,
)

# ---------------------------------------------------------------------------
# Tokenization & TF-IDF
# ---------------------------------------------------------------------------

STOP_WORDS = {
    "a", "an", "the", "is", "it", "in", "on", "at", "to", "for", "of",
    "and", "or", "but", "not", "with", "as", "by", "from", "this", "that",
    "be", "are", "was", "were", "been", "has", "have", "had", "do", "does",
    "did", "will", "would", "could", "should", "may", "might", "can",
    "its", "his", "her", "their", "our", "your", "my", "we", "they",
    "he", "she", "you", "i", "me", "us", "them", "what", "which", "who",
    "how", "when", "where", "why", "if", "then", "than", "so", "no",
    "yes", "all", "each", "every", "both", "few", "more", "most", "some",
    "any", "other", "into", "over", "such", "only", "also", "just",
    "about", "up", "out", "very", "here", "there",
}


def tokenize(text: str) -> list[str]:
    """Tokenize text into lowercase words, removing stop words."""
    words = re.findall(r"[a-z][a-z0-9_-]*", text.lower())
    return [w for w in words if w not in STOP_WORDS and len(w) > 1]


def compute_tfidf(query_tokens: list[str], documents: list[tuple[str, list[str]]]) -> list[tuple[str, float]]:
    """Compute TF-IDF similarity between query and each document.

    documents is a list of (doc_id, token_list) tuples.
    Returns list of (doc_id, score) sorted descending by score.
    """
    n_docs = len(documents)
    if n_docs == 0:
        return []

    # Document frequency for each term
    df = Counter()
    for _doc_id, tokens in documents:
        unique = set(tokens)
        for t in unique:
            df[t] += 1

    results = []
    query_tf = Counter(query_tokens)

    for doc_id, tokens in documents:
        if not tokens:
            continue
        doc_tf = Counter(tokens)
        score = 0.0
        for term in query_tf:
            if term in doc_tf:
                tf = doc_tf[term] / len(tokens)
                idf = math.log((n_docs + 1) / (df.get(term, 0) + 1)) + 1
                score += query_tf[term] * tf * idf
        results.append((doc_id, score))

    results.sort(key=lambda x: x[1], reverse=True)
    return results


# ---------------------------------------------------------------------------
# Frontmatter boosting
# ---------------------------------------------------------------------------

def frontmatter_boost(query_tokens: list[str], meta: dict) -> float:
    """Give a bonus score based on frontmatter field matches."""
    boost = 0.0
    title = meta.get("title", "").lower()
    summary = meta.get("summary", "").lower()
    tags = [t.lower() for t in meta.get("tags", [])]
    definition = meta.get("definition", "").lower() if isinstance(meta.get("definition"), str) else ""

    for token in query_tokens:
        if token in title:
            boost += 2.0
        if token in summary:
            boost += 1.0
        if token in " ".join(tags):
            boost += 1.5
        if token in definition:
            boost += 0.5

    return boost


# ---------------------------------------------------------------------------
# Search
# ---------------------------------------------------------------------------

def search_wiki(question: str, top_k: int = 10) -> list[tuple[str, dict, str, float]]:
    """Search wiki pages for a question.

    Returns list of (path, metadata, body, score) tuples,
    sorted by relevance score descending.
    """
    pages = scan_wiki_pages()
    query_tokens = tokenize(question)

    if not query_tokens:
        print("Warning: no searchable terms in query")
        return []

    # Build document corpus
    documents = []
    page_map = {}
    for fpath, meta, body in pages:
        # Skip templates, index, log
        ptype = meta.get("type", "")
        if ptype in ("index", "log"):
            continue
        full_text = f"{meta.get('title', '')} {meta.get('summary', '')} {body}"
        tokens = tokenize(full_text)
        documents.append((fpath, tokens))
        page_map[fpath] = (meta, body)

    # TF-IDF scoring
    ranked = compute_tfidf(query_tokens, documents)

    # Apply frontmatter boost
    boosted = []
    for fpath, score in ranked:
        meta, body = page_map[fpath]
        boost = frontmatter_boost(query_tokens, meta)
        boosted.append((fpath, meta, body, score + boost))

    # Sort by boosted score
    boosted.sort(key=lambda x: x[3], reverse=True)
    return boosted[:top_k]


# ---------------------------------------------------------------------------
# Answer synthesis
# ---------------------------------------------------------------------------

def extract_relevant_sections(body: str, query_tokens: list[str], max_chars: int = 500) -> str:
    """Extract the most relevant sections from a page body."""
    sections = re.split(r"\n##\s+", body)
    scored = []
    for section in sections:
        tokens = tokenize(section)
        overlap = sum(1 for t in query_tokens if t in tokens)
        scored.append((overlap, section))
    scored.sort(key=lambda x: x[0], reverse=True)

    result = []
    char_count = 0
    for _score, section in scored:
        if _score == 0:
            break
        section = section.strip()
        if char_count + len(section) > max_chars:
            remaining = max_chars - char_count
            if remaining > 50:
                result.append(section[:remaining] + "...")
            break
        result.append(section)
        char_count += len(section)

    return "\n\n".join(result) if result else body[:max_chars]


def synthesize_answer(question: str, results: list[tuple[str, dict, str, float]]) -> str:
    """Synthesize an answer from search results."""
    if not results:
        return (
            "No relevant wiki pages found for this question.\n\n"
            "**Suggestion:** Ingest source material related to this topic:\n"
            "  python ingest.py raw/articles/<relevant-article>.md"
        )

    query_tokens = tokenize(question)
    lines = [f"## Answer: {question}\n"]

    # Group by type
    by_type = {}
    for fpath, meta, body, score in results:
        if score <= 0:
            continue
        ptype = meta.get("type", "unknown")
        by_type.setdefault(ptype, []).append((fpath, meta, body, score))

    if not by_type:
        return "No relevant pages scored above threshold.\n\nTry ingesting more source material."

    # Synthesize from each type
    cited_pages = []
    for ptype in ["concept", "entity", "comparison", "source", "overview"]:
        if ptype not in by_type:
            continue
        for fpath, meta, body, score in by_type[ptype]:
            title = meta.get("title", os.path.basename(fpath))
            rel_path = os.path.relpath(fpath, WIKI_DIR)
            excerpt = extract_relevant_sections(body, query_tokens)
            lines.append(f"### From [{title}]({rel_path}) ({ptype}, score: {score:.2f})\n")
            lines.append(excerpt)
            lines.append("")
            cited_pages.append(f"- [{title}]({rel_path})")

    # Citation list
    lines.append("\n## Sources Cited\n")
    lines.extend(cited_pages)

    # Gaps
    if len(results) < 3 or all(s < 1.0 for _, _, _, s in results):
        lines.append("\n## Knowledge Gaps\n")
        lines.append("The wiki has limited information on this topic. Consider ingesting more sources.")

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

def query(question: str) -> None:
    """Search the wiki and print an answer."""
    print(f"Searching wiki for: {question}\n")

    results = search_wiki(question)
    answer = synthesize_answer(question, results)
    print(answer)

    # Log the query
    n_results = sum(1 for _, _, _, s in results if s > 0)
    append_log("query", f'Queried "{question[:80]}". Found {n_results} relevant pages.')


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print('Usage: python query.py "your question here"')
        sys.exit(1)
    query(" ".join(sys.argv[1:]))
