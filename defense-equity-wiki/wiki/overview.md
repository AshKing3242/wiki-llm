---
title: "Overview"
type: overview
sources: []
related: ["wiki/index.md", "wiki/log.md"]
created: "2026-04-08"
updated: "2026-04-08"
confidence: high
summary: "Defense Equity Research Wiki — a structured research system for Indian defense-sector equity analysis."
---

# Defense Equity Research Wiki

## Purpose

This is a structured research system for building deep, well-sourced understanding of publicly listed Indian defense-sector companies. It ingests annual reports, earnings transcripts, broker notes, and personal research, then automatically generates structured wiki pages — concepts, entities, sources, and comparisons — that interlink and compound over time.

The goal is to build an opinionated, evidence-based view of:

- **Companies** — HAL, BEL, BDL, Mazagon Dock, GRSE, Cochin Shipyard, Paras Defence, Data Patterns, and others
- **Business quality** — moats, ROCE trends, operating leverage, working capital efficiency, order book durability
- **Competitive positioning** — who wins which contracts, margin profiles, capital intensity, execution track records
- **Capital allocation** — capex cycles, dividend policy, R&D spend, capacity expansion
- **Structural drivers** — government procurement policy, export optionality, Atmanirbhar Bharat, FDI in defence, offsets
- **Management and governance** — promoter (GoI) influence, CMD tenures, board composition, subsidiary structures
- **Risks** — cyclicality, customer concentration, execution delays, regulatory overhang, geopolitical dependence

## How It Works

1. **Drop source material** into `raw/` (annual reports, transcripts, sector notes, data)
2. **Run `python ingest.py raw/<path>`** to extract concepts, entities, and comparisons
3. **Query the wiki** with `python query.py "your question"` to get sourced answers
4. **Validate** with `python lint.py` and visualize with `python map.py`
5. **Knowledge compounds** — each new source cross-links with existing pages

## Scope

This wiki covers equity research on the **Indian defense sector**, including:

- Public Sector Undertakings (DPSUs) under the Ministry of Defence
- Private-sector defense companies with significant defense revenue
- Key subsidiaries, joint ventures, and technology partners
- Regulators and procurement bodies (MoD, DPP/DAP, DRDO, OFB successors)
- Relevant concepts from equity research: valuation, profitability, capital efficiency, growth quality

## Operating Model

Every page has YAML frontmatter with a confidence score. Sources are always cited. When evidence conflicts, both positions are noted. The wiki is designed to surface what you know, what you don't know, and where the gaps are — so research effort is directed where it matters most.

## Current State

The wiki has just been initialized with sample source material across annual reports, transcripts, sector notes, and investor notes. Run `python map.py` to see the current knowledge landscape.

## Next Action

Ingest your own research material into `raw/` and run `python ingest.py raw/<path>` to grow the knowledge base.
