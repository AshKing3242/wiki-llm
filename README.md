# wiki-llm — AI Tool Intelligence Hub

A Karpathy-style LLM knowledge wiki for tracking the AI tool ecosystem. Drop source material into `raw/`, run Python scripts to ingest, query, validate, and map your knowledge.

## Setup

**Requirements:** Python 3.10+ with PyYAML (included in most distributions).

```bash
# Clone the repo
git clone <repo-url> && cd wiki-llm

# Verify Python and PyYAML
python3 -c "import yaml; print('Ready')"

# If PyYAML is missing:
pip install pyyaml
```

No other dependencies required. All scripts use the standard library + PyYAML.

## How It Works

```
raw/          →  You add files here (papers, articles, code, data)
wiki/         →  Python scripts maintain this (concepts, entities, sources, comparisons)
```

| Directory       | What goes here                          |
|-----------------|-----------------------------------------|
| `raw/articles/` | Blog posts, essays, web articles (.md, .txt)  |
| `raw/papers/`   | Research papers (.md, .txt, .pdf*)      |
| `raw/repos/`    | Code files, READMEs from notable repos  |
| `raw/data/`     | Datasets, benchmarks, evaluation results|
| `raw/assets/`   | Images, diagrams, figures               |

*PDF support requires text content; binary PDFs need manual conversion first.

## Commands

### `python ingest.py <path>`

Ingest a raw file into the wiki. Extracts concepts, entities, and comparisons, creates/updates wiki pages, and regenerates the index.

```bash
python ingest.py raw/articles/claude-code-review.md
```

**What it does:**
1. Reads the file and classifies it (article/paper/repo/data)
2. Extracts a title and generates a source page
3. Finds concept definitions (pattern matching: "X is a Y", known AI terms)
4. Detects entities (models, companies, frameworks, people)
5. Detects comparisons ("X vs Y", "compared to", "unlike")
6. Creates/updates pages, checking for near-duplicates (Levenshtein distance < 3)
7. Regenerates `wiki/index.md` and appends to `wiki/log.md`

### `python query.py "<question>"`

Search the wiki and get an answer synthesized from relevant pages.

```bash
python query.py "What are the tradeoffs between RAG and fine-tuning?"
python query.py "Compare Claude Code, Cursor, and Aider"
```

**How it works:** TF-IDF keyword matching with frontmatter boosting (title/summary/tags get extra weight). Returns ranked excerpts with source citations.

### `python lint.py [--fix]`

Validate the wiki for structural issues.

```bash
python lint.py        # Report issues
python lint.py --fix  # Auto-fix what can be fixed (e.g., regenerate index)
```

**Checks:**
- Missing frontmatter fields
- Duplicate or near-duplicate titles
- Orphan pages (no incoming links)
- Broken source paths
- Index coverage gaps

### `python map.py`

Generate a topic map showing the wiki's structure and knowledge gaps.

```bash
python map.py
```

**Outputs to `wiki/map.md`:**
- Page counts by type
- Concepts clustered by theme (retrieval, training, agents, coding, etc.)
- Entities grouped by category (model, framework, organization, tool)
- Cross-reference list
- Orphan and stub pages
- Knowledge gaps and suggestions

## Example Workflow

```bash
# 1. Save an article as markdown in raw/
cat > raw/articles/rag-vs-finetuning.md << 'EOF'
# RAG vs Fine-Tuning: When to Use Which

Retrieval-Augmented Generation (RAG) is a technique that augments LLM
responses with retrieved context from an external knowledge base...

Fine-tuning refers to the process of further training a pre-trained
model on a specific dataset...
EOF

# 2. Ingest it
python ingest.py raw/articles/rag-vs-finetuning.md

# 3. See what was created
python map.py

# 4. Ask a question
python query.py "When should I use RAG vs fine-tuning?"

# 5. Validate
python lint.py
```

## Repository Structure

```
wiki-llm/
├── CLAUDE.md              # Agent instructions and rules
├── README.md              # This file
├── .gitignore
├── ingest.py              # Ingest raw files into wiki pages
├── query.py               # Search and answer from the wiki
├── lint.py                # Validate wiki structure
├── map.py                 # Generate topic map
├── wiki_utils.py          # Shared utilities
├── raw/
│   ├── articles/          # Blog posts, essays
│   ├── papers/            # Research papers
│   ├── repos/             # Code from notable repos
│   ├── data/              # Datasets, benchmarks
│   └── assets/            # Images, diagrams
└── wiki/
    ├── index.md           # Master index of all pages
    ├── log.md             # Append-only action log
    ├── overview.md        # Wiki purpose and state
    ├── concepts/          # Concept pages + template
    ├── entities/          # Entity pages + template
    ├── sources/           # Source pages + template
    └── comparisons/       # Comparison pages + template
```
