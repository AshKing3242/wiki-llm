---
title: "Overview"
type: overview
sources: []
related: ["wiki/index.md", "wiki/log.md"]
created: "2026-04-08"
updated: "2026-04-08"
confidence: high
summary: "AI Tool Intelligence Hub — a personal research wiki for the LLM/AI tool ecosystem."
---

# AI Tool Intelligence Hub

## Purpose

This is a personal research system for tracking the LLM and AI tool ecosystem. It ingests articles, papers, GitHub repos, and product pages, then automatically generates structured wiki pages — concepts, entities, sources, and comparisons — that interlink and compound over time.

The goal is to build an opinionated, well-sourced understanding of:

- **AI coding tools** — Claude Code, Cursor, Aider, Copilot, Devin, and others
- **LLM frameworks** — LangChain, LlamaIndex, AutoGen, CrewAI, DSPy
- **Foundation models** — GPT-4, Claude, Gemini, Llama, Mistral, and their variants
- **Key concepts** — RAG, fine-tuning, agents, tool use, evaluation, alignment
- **The companies and people** — OpenAI, Anthropic, Google DeepMind, Meta AI, key researchers

## How It Works

1. **Drop source material** into `raw/` (articles, papers, code, data)
2. **Run `python ingest.py raw/<path>`** to extract concepts, entities, and comparisons
3. **Query the wiki** with `python query.py "your question"` to get sourced answers
4. **Validate** with `python lint.py` and visualize with `python map.py`
5. **Knowledge compounds** — each new source cross-links with existing pages

## Current State

The wiki has just been initialized. The directory structure, templates, and Python tooling are in place. No source material has been ingested yet.

## Next Action

Add a file to `raw/articles/` or `raw/papers/` and run `python ingest.py raw/<path>` to create the first wiki pages.
