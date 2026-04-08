# defense-equity-wiki — Defense Sector Equity Research Wiki

A structured knowledge system for Indian defense-sector equity research. Drop source material into `raw/`, run Python scripts to ingest, query, validate, and map your research.

## Setup

**Requirements:** Python 3.10+ with PyYAML (included in most distributions).

```bash
# Clone the repo
git clone <repo-url> && cd defense-equity-wiki

# Verify Python and PyYAML
python3 -c "import yaml; print('Ready')"

# If PyYAML is missing:
pip install pyyaml
```

No other dependencies required. All scripts use the standard library + PyYAML.

## How It Works

```
raw/          →  You add files here (annual reports, transcripts, notes, data)
wiki/         →  Python scripts maintain this (concepts, entities, sources, comparisons)
```

| Directory              | What goes here                                        |
|------------------------|-------------------------------------------------------|
| `raw/annual-reports/`  | Company annual reports, investor presentations (.md, .txt) |
| `raw/transcripts/`    | Earnings call transcripts, AGM transcripts            |
| `raw/sector-notes/`   | Broker research, sector reports, policy notes         |
| `raw/investor-notes/` | Personal research notes, thesis write-ups             |
| `raw/data/`           | Financial data, order book snapshots, export data     |
| `raw/assets/`         | Charts, diagrams, org structure images                |

## Commands

### `python ingest.py <path>`

Ingest a raw file into the wiki. Extracts equity-research concepts, defense-sector entities, and comparisons, creates/updates wiki pages, and regenerates the index.

```bash
python ingest.py raw/annual-reports/hal-fy24.md
```

**What it does:**
1. Reads the file and classifies it (annual-report/transcript/sector-note/investor-note/data)
2. Extracts a title and generates a source page
3. Finds concept definitions (moat, ROCE, operating leverage, order book quality, etc.)
4. Detects entities (companies, promoters, regulators, subsidiaries, management)
5. Detects comparisons ("X vs Y", "compared to", business model differences)
6. Creates/updates pages, checking for near-duplicates (Levenshtein distance < 3)
7. Regenerates `wiki/index.md` and appends to `wiki/log.md`

### `python query.py "<question>"`

Search the wiki and get an answer synthesized from relevant pages.

```bash
python query.py "What is HAL's order book composition?"
python query.py "Compare BEL and BDL on capital intensity"
python query.py "Which defense companies have export optionality?"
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
- Concepts clustered by theme (profitability, capital allocation, order book, valuation, etc.)
- Entities grouped by category (company, subsidiary, regulator, promoter, management)
- Cross-reference list
- Orphan and stub pages
- Knowledge gaps and suggestions

## Example Workflow

```bash
# 1. Save an annual report summary as markdown in raw/
cat > raw/annual-reports/bdl-fy24.md << 'EOF'
# BDL FY24 Annual Report Summary

Bharat Dynamics Limited (BDL) is a Miniratna Category-I PSU under the
Ministry of Defence. BDL reported revenue of Rs 3,083 crore in FY24,
with an EBITDA margin of 18.2%. The order book stood at Rs 19,400 crore,
providing 6.3x revenue visibility...
EOF

# 2. Ingest it
python ingest.py raw/annual-reports/bdl-fy24.md

# 3. See what was created
python map.py

# 4. Ask a question
python query.py "What is BDL's order book visibility?"

# 5. Validate
python lint.py
```

## Repository Structure

```
defense-equity-wiki/
├── CLAUDE.md              # Agent instructions and rules
├── README.md              # This file
├── .gitignore
├── ingest.py              # Ingest raw files into wiki pages
├── query.py               # Search and answer from the wiki
├── lint.py                # Validate wiki structure
├── map.py                 # Generate topic map
├── wiki_utils.py          # Shared utilities
├── raw/
│   ├── annual-reports/    # Company annual reports
│   ├── transcripts/       # Earnings call transcripts
│   ├── sector-notes/      # Broker research, sector reports
│   ├── investor-notes/    # Personal research notes
│   ├── data/              # Financial data, order books
│   └── assets/            # Charts, diagrams
└── wiki/
    ├── index.md           # Master index of all pages
    ├── log.md             # Append-only action log
    ├── overview.md        # Wiki purpose and state
    ├── concepts/          # Equity-research concept pages + template
    ├── entities/          # Defense-sector entity pages + template
    ├── sources/           # Source pages + template
    └── comparisons/       # Comparison pages + template
```
