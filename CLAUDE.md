# CLAUDE.md — Agent Instructions for wiki-llm

## Repository Layout

```
raw/          # Immutable source material (articles, papers, repos, data, assets)
wiki/         # Agent-maintained knowledge base
```

## Core Rules

### raw/ is immutable
- NEVER modify, rename, move, or delete anything under `raw/`.
- Files in `raw/` are ingested into `wiki/` but the originals stay untouched.

### wiki/ is agent-maintained
- All wiki pages live under `wiki/`.
- Every page MUST use YAML frontmatter with these fields:

```yaml
---
title: "<page title>"
type: "<concept | entity | source | comparison | index | log | overview>"
sources: []          # list of raw/ paths or URLs that informed this page
related: []          # list of wiki/ paths to related pages
created: "YYYY-MM-DD"
updated: "YYYY-MM-DD"
confidence: "<high | medium | low | speculative>"
summary: "<one-line summary>"
---
```

### Page Management
- **Prefer updating existing pages** over creating duplicates. Search wiki/ before creating a new page.
- **Preserve uncertainty and contradictions explicitly.** If sources disagree, note both positions.
- **Never silently delete pages.** Deprecate by adding `status: deprecated` to frontmatter and linking to the replacement.
- **Always update `wiki/index.md`** after creating or merging pages.
- **Always append actions to `wiki/log.md`** with a timestamped entry describing what was done and why.

## Standard Operations

### `ingest <path>`
1. Read the file or directory at `<path>` (must be under `raw/`).
2. Extract key concepts, entities, claims, and relationships.
3. For each concept/entity/claim, either update an existing wiki page or create a new one.
4. Create or update a source page under `wiki/sources/`.
5. Update `wiki/index.md` with any new pages.
6. Append a log entry to `wiki/log.md`.

### `query <question>`
1. Search existing wiki pages for relevant information.
2. Synthesize an answer from wiki content, citing sources.
3. If the wiki lacks information, say so and suggest what to ingest.
4. Append a log entry to `wiki/log.md`.

### `lint`
1. Check every wiki page for valid YAML frontmatter (all required fields present).
2. Verify all `sources` paths exist in `raw/` or are valid URLs.
3. Verify all `related` paths exist in `wiki/`.
4. Check `wiki/index.md` lists every wiki page.
5. Report issues and fix what can be auto-fixed.
6. Append a log entry to `wiki/log.md`.

### `map`
1. Print a tree of all wiki pages grouped by type.
2. List cross-references between pages.
3. Identify orphaned pages (no incoming links) and stub pages (minimal content).
4. Suggest merges, splits, or new pages to fill gaps.
5. Append a log entry to `wiki/log.md`.
