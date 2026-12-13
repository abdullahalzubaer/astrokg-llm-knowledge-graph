# AstroKG: Building and querying an astroparticle physics knowledge graph with LLMs

LLMs read INSPIRE-HEP abstracts and extract which experiments and sky objects a paper is about; the result is an RDF
knowledge graph (SKOS vocabulary, SIMBAD identifiers) that you can query in plain English (LLM → SPARQL). Two
benchmarks compare 8 LLMs on both tasks.

**Live demo: [astrokg.streamlit.app](https://astrokg.streamlit.app/)** (ask the graph; a limited number of
questions per visitor)

![The demo app: a question in plain English, the answer, and the papers behind it as a network](docs/img/demo_ask_v2.png)

## Results at a glance

Q1: does the LLM find the experiments whose data a paper uses (F1 against INSPIRE's labels)? Q2: does the LLM turn a
question into a SPARQL query with the correct answer? Details, intervals and costs: technical report [`technical_report/technical_report.pdf`](technical_report/technical_report.pdf).

<!-- results:start (scripts/make_report.py) -->
| Method | Q1: F1 (experiments) | Q2: correct answers (of 30) |
|---|---|---|
| Text search (baseline) | 0.863 | – |
| Qwen3.6-35B-A3B | 0.920 | 30 |
| Claude Sonnet 5.5 (paid) | 0.918 | 29 |
| gemma4-31b-it | 0.909 | 30 |
| gpt-oss-120b | 0.907 | 27 |
| Claude Haiku 5.5 (paid) | 0.902 | 26 |
| qwen38-27b | 0.898 | 30 |
| DeepSeek-V4-Flash | 0.877 | 30 |
| granite-4.1-3b | 0.853 | 13 |
<!-- results:end -->

## Pipeline

```
INSPIRE API ─► papers ─► LLM extraction ─► RDF graph ─► NL question → SPARQL ─► answer ─► demo app
  step 1                   step 2a            step 3      step 4a                           step 7
                           step 2b: benchmark Q1,           step 4b: benchmark Q2
                           choose the model
```

## Where to read

**Start here:** [`docs/how_it_works.md`](docs/how_it_works.md), then the steps in order.

| Step | What | Doc | Script |
|---|---|---|---|
| 1 | Fetch 1,050 papers with INSPIRE's experiment labels | [`step1_data.md`](docs/step1_data.md) | `01_fetch_inspire.py` |
| 2 | LLM extraction (2a), benchmark Q1 against INSPIRE + choose the model (2b) | [`step2_extraction.md`](docs/step2_extraction.md) | `02_extract.py`, `02b_score_extraction.py` |
| 3 | RDF graph from all papers (best model), vocabulary as SKOS | [`step3_graph.md`](docs/step3_graph.md) | [`03_build_graph.py`](scripts/03_build_graph.py) |
| 4 | NL question → SPARQL (4a), benchmark Q2 (4b) | [`step4_questions.md`](docs/step4_questions.md) | [`04_ask.py`](scripts/04_ask.py), [`04b_score_questions.py`](scripts/04b_score_questions.py) |
| 5 | QLoRA fine-tuned small model | future work | |
| 7 | Demo app: ask, explore, inspect papers | [`step7_demo.md`](docs/step7_demo.md) | [`app.py`](app.py) |

Also: [`docs/basics.md`](docs/basics.md) (the physics in simple words), [`RESEARCH.md`](RESEARCH.md) (questions,
schema, limitations), [`PROGRESS.md`](PROGRESS.md) (status, log), [`AGENTS.md`](AGENTS.md) (rules for this repo).

## Quick start

```bash
git clone https://github.com/abdullahalzubaer/astrokg-llm-knowledge-graph && cd astrokg-llm-knowledge-graph
python3.10 -m venv .venv && .venv/bin/pip install -e ".[graph,app]"
printf 'ASTROKG_PUBLIC=1\nastrokg_demo_openrouter_api=YOUR_OPENROUTER_KEY\n' > .env
.venv/bin/streamlit run app.py --server.address localhost   # demo app on localhost:8501
```

The Ask page needs an LLM: with an [OpenRouter key](https://openrouter.ai/keys) in `.env` (never committed) it uses
the same seven models as the live demo, at well under one cent per question. Without a key the other pages still
work. The graph (`graph/astrokg.ttl`) and the results are in the repo, so nothing has to be rebuilt. The other
endpoints in [`endpoints.yaml`](endpoints.yaml) are the ones used for the benchmarks.

## Limitations

- INSPIRE's label is the correct answer in Q1, but it names a paper's main experiment only: some "errors" are right.
- Q2 has a ceiling: several models answer every question, so it cannot rank the strongest ones.
- Small test sets (the Q2 questions written with Claude's help); more in [`RESEARCH.md`](RESEARCH.md).

## Data and licence

- **INSPIRE-HEP:** paper metadata is CC0. Abstracts are republished only where INSPIRE's
  [terms of use](https://help.inspirehep.net/knowledge-base/terms-of-use/) allow it (source arXiv or CERN):
  `data/public/abstracts_cc0.jsonl`. The others are not in this repo.
- **SIMBAD:** this research has made use of the SIMBAD database, operated at CDS, Strasbourg, France.
- **Crab Nebula image** (`assets/crab_nebula.jpg`, in the app): NASA, ESA, J. Hester and A. Loll (Arizona State
  University), public domain ([Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Crab_Nebula.jpg)).
- **Code:** [MIT](LICENSE).
