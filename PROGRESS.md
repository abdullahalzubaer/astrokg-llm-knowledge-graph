# PROGRESS

One screen: what is done, what is open, what needs a decision. Plan: `RESEARCH.md`. Old log: `docs/log.md`.

## Steps

| Step | What | Status |
|---|---|---|
| 0 | Repo structure, docs | done |
| 1 | Fetch INSPIRE-HEP papers | done |
| 2 | LLM extraction (2a) + benchmark Q1 (2b) | done: 8 models × 250 test, Q1 scored, Qwen3.6 chosen; Qwen3.6 × 800 train: 797 valid, 3 time-outs |
| 3 | RDF knowledge graph (rdflib, SKOS vocabulary) | done: `graph/astrokg.ttl`, 1,050 papers, 9,444 triples |
| 4 | NL → SPARQL (4a) + benchmark Q2 (4b) | done: 8 models × 30 questions, `results/q2_questions.csv` |
| 5 | QLoRA fine-tuning | future work |
| 6 | README results, GitHub | done: public repo |
| 7 | Demo app, local and public | done: https://astrokg.streamlit.app/ |

## Findings

- Data: 1,050 papers (10 experiments × 105): 250 test, 800 train; 2017–2026, median abstract 167 words.
- 97 % of papers name their own experiment in title or abstract (1,018 / 1,050): roughly the best recall possible.
- 2/3 are conference papers (ICRC proceedings); 78 papers have more than one experiment label.
- Q1 (`results/q1_extraction.csv`): LLMs beat text search through precision; top 6 models about equal
  (overlapping intervals); best F1 Qwen3.6-35B (university endpoint) → chosen for the graph. 7 of 2,000 calls failed (loops, step 2 W1).
- Q2 (`results/q2_questions.csv`): 4 open-weight models 30/30 (DeepSeek-V4-Flash, Qwen3.6, qwen38-27b, Gemma4-31B),
  Claude Sonnet 5.5 29, gpt-oss-120b 27, Claude Haiku 5.5 26, Granite-3B 13. Ceiling: the test does not separate
  the top models. Most errors of the big models: right items plus an extra count column (W2); real errors on q26/q27.

## Decisions waiting on you

None.

## Log (latest; older entries in `docs/log.md`)

Format: `### YYYY-MM-DD`, newest first; `**HH:MM** **Title** — what was done`.

### 2026-11-30

- **Technical report replaces the old report** — `technical_report/technical_report.tex` (two-column acmart, 4 pages incl. the two prompts as appendix):
  narrative (introduction, data and pipeline, Q1, Q2, limitations, conclusion), pipeline figure, Table 1 next to
  the F1 figure, bold/underlined best and second best, intervals and endpoints in the captions, cost and speed
  as text (no "free": university endpoints are not billed per token); short definitions of a few terms in
  `docs/basics.md` (section 2).
  `report/report.tex` and its PDF deleted; `make_report.py` writes only what this report uses; README and
  step 2 doc link to `technical_report/technical_report.pdf`. Folder `report/` renamed to `technical_report/`.
- **Demo wording** — Tech stack page: university endpoints instead of "(free)".

### 2026-11-29

- **Public demo live** — https://astrokg.streamlit.app/ (Streamlit Community Cloud; Hugging Face Spaces now needs a
  paid plan). Public mode: gemma4-31b-it (default), Qwen3.6-35B, gpt-oss-120b via OpenRouter, one $5-capped key, answer cache, 20 questions per
  visitor, 300 per hour (step 7, D11). Tested in a clean environment from `requirements.txt`.
- **GitHub** — public repo; README with generated results table, screenshots, limitations, data licence; MIT.
  Interview notes and job references removed from the docs; fine-tuning (step 5) marked as future work.

### 2026-11-26

- **Abstracts: which may be published** — INSPIRE's terms: metadata CC0, abstracts only from arXiv/CERN. Step 1
  now records `abstract_source` (rebuild from cache identical otherwise); `scripts/06_public_abstracts.py` writes
  the 588 CC0 abstracts to `data/public/` (committed); `papers.jsonl` stays out of git. App shows only these.
- **Demo doc** — `docs/step7_demo.md` (pages, D1–D10, W1–W4, public deployment plan); app committed.
- **Demo app, local** — `app.py` (Streamlit): tab Ask (question → query → answer, papers behind the answer,
  their picture), tab Explore (one source or experiment), tab How it works. Drawing code shared with
  `visualize.py` in `src/astrokg/view.py`. Free models only; runs on localhost.
- **Demo app, more pages** — left menu with description and graph numbers; Paper inspector (abstract, LLM vs
  INSPIRE, sky objects with SIMBAD links, raw LLM answer, picture); Tech stack; detailed How it works
  (numbers from `results/`); downloads: answer as CSV, whole graph as Turtle.
- **Report: Q2 section** — `make_report.py` writes the Q2 table and numbers (from `results/q2_*.csv`, incl. the new
  `q2_errors.csv`); `report/report.pdf` rebuilt (Q2 section, abstract, cost, limitations).
- **Step 4b run** — `scripts/04b_score_questions.py`: 8 models × 30 questions (2 retries, 60 s query limit, scorer
  tested on 17 alternative queries). Claude cost $0.11. Results above; errors sorted by kind (extra column,
  empty, other, no valid query).
- **Step 4a built** — `prompts/sparql_v1.md` (graph description, rules, 3 examples, none from the test),
  `src/astrokg/sparql.py` (LLM → check: valid, SELECT only → one retry → run) and `scripts/04_ask.py`. Tested:
  Crab question with Qwen3.6, a count with gpt-oss-120b; retry and refusal paths with a fake model.
  Empty answer from a misspelled name → "Did you mean ...?" by spelling (no LLM); entity linking noted as W4 fix.
- **Q2 test questions drafted** — `questions/q2_v1.yaml`, 30 questions (10 easy / medium / hard by a fixed
  rule); `scripts/04_check_questions.py` recomputes every answer from the raw files without SPARQL: 30/30 match. It found two graph bugs, now fixed: `exp:H.E.S.S.`
  (final dot breaks SPARQL → `exp:HESS`) and source URIs merging different names (γ, 𝛾, $γ → `_`; now encoded).
  Checked end to end (fresh rebuild identical; wording; levels; 12 alternative queries scored as expected); frozen.
- **Step 3 built** — `scripts/03_build_graph.py` → `graph/astrokg.ttl` (9,444 triples). SIMBAD resolved 302 of
  852 source names (cache `graph/simbad_cache.json`); hand check: 3 wrong (W1). Crab, Crab Nebula, Crab nebula →
  one node `src:M_1`; 4 papers without LLM answer (W3).
- **Graph: RDF instead of Neo4j** — goal: FAIR, controlled vocabularies, semantic enrichment →
  RDF + SKOS + SPARQL (rdflib, no server, no Docker). Step 4 becomes NL → SPARQL. Schema in `RESEARCH.md`.
  Step 3 plan in `docs/step3_graph.md`: only our 10 experiments (D5); source names via SIMBAD (D7).
- **Train extraction done** — Qwen3.6 × 800 train papers: 797 valid, 3 time-outs left after one retry (loop, W1).
  The laptop's sleep froze the run (dead connections, no time-out); restarted, it resumed. Docs: short versions
  of steps 1–2, B2 (LLMs rarely infer unnamed experiments), text search vs graph clarified in how_it_works.
- **Steps renumbered in run order** — benchmark joins the step it measures: 1 data, 2 extraction + Q1, 3 graph,
  4 NL → Cypher + Q2, 5 QLoRA (old 6), 6 GitHub, 7 demo. `05_score_extraction.py` → `02b_score_extraction.py`;
  `docs/step5_benchmark.md` merged into `docs/step2_extraction.md` (old D1–D4 → D9–D12).
  `overview.md` → `how_it_works.md`. README is the doc map; every doc links back. Entries below use the old numbers.

- **Q1 scored, Qwen3.6 chosen** — `scripts/05_score_extraction.py` with text-search baseline, bootstrap intervals;
  Claude Sonnet/Haiku 5.5 via OpenRouter ($0.85); aliases IceTop, ORCA6, brackets; docs: overview, step 2, step 5.
  Qwen3.6 extracting the 800 train papers. Report started: `report/report.tex` (Setup, Q1, cost, limitations;
  numbers and figure from `scripts/make_report.py`), 2 pages.

### 2026-11-25

- **23:30** **Step 2 smoke test: 30/30 valid** — 6 free models (4 NHR@FAU, 2 InnKube) in `endpoints.yaml`;
  pydantic-ai with NativeOutput (JSON schema as `response_format`), Pydantic validation, 2 retries;
  `scripts/02_extract.py`; 5 papers per model, 0 retries; 0.6–64 s per paper (median). Alias "IceCube Upgrade"
  added, Gen2 not (`docs/step2_extraction.md` D1, B1); reasoning left on (D2).

- **22:00** **Step 8 planned** — optional public demo after step 5; capped paid key, read-only queries.

- **21:30** **Step 1 done: 1,050 INSPIRE papers** — `scripts/01_fetch_inspire.py` (cached raw pages in `data/raw/`),
  controlled vocabulary `vocab/experiments.yaml` (INSPIRE spells names differently, e.g. KM3Net / KM3NeT), 1 test.

- **21:00** **Data size checked, basics notes** — INSPIRE has 199–777 labelled papers per experiment since 2016;
  precision check without hand labels: script (name in abstract?) + LLM judge; `docs/basics.md` started (Q1).

- **20:00** **Kickoff** — repo structure modelled on GradeLegal++ (README, AGENTS, PROGRESS, RESEARCH, docs/log);
  INSPIRE API checked: experiment labels exist mainly on collaboration papers.
