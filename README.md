# wiki-llm

A Karpathy-style LLM knowledge wiki. Drop source material into `raw/`, then use an AI agent to distill it into a structured, interlinked wiki.

## How It Works

```
raw/          →  you add files here (papers, articles, code, data)
wiki/         →  the agent maintains this (concepts, entities, sources, comparisons)
```

## Adding Source Material

Put files into the appropriate `raw/` subdirectory:

| Directory       | What goes here                          |
|-----------------|-----------------------------------------|
| `raw/articles/` | Blog posts, essays, web articles        |
| `raw/papers/`   | Research papers (PDF, markdown, txt)    |
| `raw/repos/`    | Code repositories or notable files      |
| `raw/data/`     | Datasets, benchmarks, evaluation results|
| `raw/assets/`   | Images, diagrams, figures               |

Files in `raw/` are never modified by the agent.

## Agent Commands

### `ingest <path>`
Process a file or directory from `raw/` into wiki pages.

```
ingest raw/papers/attention-is-all-you-need.pdf
```

The agent will extract concepts, entities, and claims, then create or update wiki pages and link them together.

### `query <question>`
Ask a question and get an answer synthesized from the wiki.

```
query What are the main differences between GPT and BERT?
```

### `lint`
Validate all wiki pages: check frontmatter, verify links, ensure index is complete.

```
lint
```

### `map`
Visualize the wiki structure: page tree, cross-references, orphans, and gaps.

```
map
```

## Recommended First Workflow

1. **Add a source file:**
   ```
   cp ~/some-paper.pdf raw/papers/
   ```

2. **Ingest it:**
   ```
   ingest raw/papers/some-paper.pdf
   ```

3. **Check what was created:**
   ```
   map
   ```

4. **Ask a question:**
   ```
   query What are the key contributions of the paper?
   ```

5. **Validate everything:**
   ```
   lint
   ```

## Structure

- `CLAUDE.md` — Agent instructions and rules
- `wiki/index.md` — Master index of all wiki pages
- `wiki/log.md` — Append-only action log
- `wiki/overview.md` — Purpose and current state of the wiki
- `wiki/concepts/` — Concept pages (techniques, architectures, ideas)
- `wiki/entities/` — Entity pages (models, orgs, people, datasets)
- `wiki/sources/` — Source pages (one per ingested file)
- `wiki/comparisons/` — Comparison pages (X vs Y analyses)
