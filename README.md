# AstroKG: Building and querying an astroparticle physics knowledge graph with LLMs

LLM-based entity and relation extraction from INSPIRE-HEP papers into an RDF knowledge graph (SKOS vocabulary),
natural-language-to-SPARQL querying, and a benchmark of several LLMs (plus a QLoRA fine-tuned model).

## Where to read

**Start here:** [`docs/how_it_works.md`](docs/how_it_works.md), then the steps in order.

| Understand | |
|---|---|
| [`docs/how_it_works.md`](docs/how_it_works.md) | who does what, one real LLM call, what is hand-made vs automatic |
| [`docs/basics.md`](docs/basics.md) | astroparticle physics in simple words (Q&A) |

Steps, in the order they run (each doc: what we do and why; results go in the report):

| Step | What | Doc | Script |
|---|---|---|---|
| 1 | Fetch 1,050 papers with INSPIRE's experiment labels | [`step1_data.md`](docs/step1_data.md) | `01_fetch_inspire.py` |
| 2 | LLM extraction (2a), benchmark Q1 against INSPIRE + choose the model (2b) | [`step2_extraction.md`](docs/step2_extraction.md) | `02_extract.py`, `02b_score_extraction.py` |
| 3 | RDF graph from all papers (best model), vocabulary as SKOS | [`step3_graph.md`](docs/step3_graph.md) | [`03_build_graph.py`](scripts/03_build_graph.py) |
| 4 | NL question → SPARQL (4a), benchmark Q2 (4b) | [`step4_questions.md`](docs/step4_questions.md) | [`04_ask.py`](scripts/04_ask.py), [`04b_score_questions.py`](scripts/04b_score_questions.py) |
| 5 | QLoRA fine-tuned small model (optional) | not yet | |
| 7 | Demo app: ask, explore, inspect papers (local; public planned) | [`step7_demo.md`](docs/step7_demo.md) | [`app.py`](app.py) |

| Status and plan | |
|---|---|
| [`PROGRESS.md`](PROGRESS.md) | done / open / decisions waiting, latest log (older: `docs/log.md`) |
| [`RESEARCH.md`](RESEARCH.md) | questions, data, graph schema, plan, limitations |
| [`report/report.pdf`](report/report.pdf) | results (LaTeX; numbers from `scripts/make_report.py`) |
| [`AGENTS.md`](AGENTS.md) | rules for working in this repo (people and coding agents) |

## Pipeline

```
INSPIRE API ─► papers ─► LLM extraction ─► RDF graph ─► NL question → SPARQL ─► answer
  step 1                   step 2a            step 3      step 4a
                           step 2b: benchmark Q1,           step 4b: benchmark Q2
                           choose the model
step 5 (optional): QLoRA small model trained on the best model's extraction
```

## Layout

```
data/        papers.jsonl (1,050 INSPIRE papers), raw API pages; built by step 1, never edited by hand, not in git
             public/abstracts_cc0.jsonl: the 588 abstracts INSPIRE allows to republish (arXiv source)
vocab/       controlled vocabulary of experiments (hand-made)
graph/       astrokg.ttl (the RDF graph) and the SIMBAD cache; built by step 3
questions/   q2_v1.yaml: the 30 frozen test questions with correct SPARQL (step 4b)
prompts/     versioned prompts (extraction, NL → SPARQL)
scripts/     one script per step (0Nb = benchmark of step N), plus query.py and visualize.py to explore the graph
src/astrokg/ shared code: LLM client, schema, vocabulary, metrics, SPARQL (ask, check, score)
results/     numbers only (tables, metrics), committed
runs/        raw LLM outputs per run (git-ignored)
tests/       small unit tests
endpoints.yaml   every model and its endpoint (keys in .env)
```

## Quick start

```bash
python3.10 -m venv .venv && .venv/bin/pip install -e ".[dev]"
# API keys in .env (never committed): nhr_fau_api, innkube_api, openrouter_api (names from endpoints.yaml)
.venv/bin/pip install -e ".[graph,app]" && .venv/bin/streamlit run app.py   # demo app on localhost:8501
```

Results: [`report/report.pdf`](report/report.pdf).
