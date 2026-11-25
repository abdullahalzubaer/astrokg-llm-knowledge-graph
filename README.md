# AstroKG: Building and querying an astroparticle physics knowledge graph with LLMs

LLM-based entity and relation extraction from INSPIRE-HEP papers into a Neo4j knowledge graph,
natural-language-to-Cypher querying, and a benchmark of several LLMs (plus a QLoRA fine-tuned model).

## Where to read

| File | What |
|---|---|
| `PROGRESS.md` | steps done / open, decisions, latest log (**read first**) |
| `RESEARCH.md` | questions, data, graph schema, plan per step |
| `AGENTS.md` | rules for working in this repo (people and coding agents) |
| `docs/step1_data.md` | step 1: how the papers were fetched, data format |
| `docs/basics.md` | astroparticle physics in simple words (Q&A) |
| `docs/log.md` | older log entries |

## Pipeline

```
INSPIRE-HEP API ─► papers.jsonl ─► LLM extraction ─► Neo4j graph ─► NL question ─► Cypher ─► answer
   (step 1)                       (step 2, Pydantic)    (step 3)        (step 4, LLM)
                     benchmark of every LLM step against INSPIRE labels (step 5); QLoRA model (step 6)
```

## Layout

```
data/        papers.jsonl (1,050 INSPIRE papers), raw API pages; built by step 1, never edited by hand
vocab/       controlled vocabulary of experiments (hand-made)
prompts/     versioned prompts (extraction, NL → Cypher)
scripts/     one script per step: 01_fetch_inspire.py, 02_extract.py, ...
src/astrokg/ shared code: LLM client, schema, graph loading, metrics
results/     numbers only (tables, metrics), committed
runs/        raw LLM outputs per run (git-ignored)
tests/       small unit tests
endpoints.yaml   every model and its endpoint (keys in .env)
```

## Quick start

```bash
python3.10 -m venv .venv && .venv/bin/pip install -e ".[dev]"
cp .env.example .env    # add API keys
```

Results: none yet (see `PROGRESS.md`).
