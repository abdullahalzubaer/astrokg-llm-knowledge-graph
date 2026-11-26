# RESEARCH

## Goal

Build a small knowledge graph of astroparticle physics papers with LLMs and query it in natural language,
then measure how well different LLMs do each step. Mirrors the FAU Physics-LLM work package
"LLM-based information retrieval" on a weekend scale.

## Questions

| # | Question | Measured by |
|---|---|---|
| Q1 | How well do LLMs extract experiments and messengers from abstracts? | precision / recall / F1 vs INSPIRE labels |
| Q2 | How well do LLMs turn natural-language questions into Cypher? | execution accuracy on ~25 hand-written questions |
| Q3 | Does a small QLoRA fine-tuned model come close to large models on Q1? (optional) | same F1 as Q1 |

## Data (step 1)

- Source: public INSPIRE-HEP REST API (`inspirehep.net/api/literature`), no key needed.
- Checked 2026-11-25: recent astro-ph.HE papers mostly have **no** experiment labels; papers of large
  collaborations do (field `accelerator_experiments`, e.g. `ICECUBE`), plus curated keywords (`neutrino: flux`).
- Done: 105 papers each from 10 experiments (IceCube, KM3NeT, ANTARES, H.E.S.S., MAGIC, VERITAS, HAWC,
  LHAASO, Pierre Auger, Fermi-LAT), newest first since 2016 → 250 test + 800 train (random, seed 42).
- Kept only papers with an abstract of at least 50 words that INSPIRE labels with the queried experiment.
- No hand labels. Precision check instead: is each extracted name in the abstract? plus an LLM judge.

## Graph schema (steps 2–3)

| Node | Example | Edge |
|---|---|---|
| Paper | INSPIRE record 2134567 | `(Paper)-[:USES_DATA_FROM]->(Experiment)` |
| Experiment | IceCube | `(Experiment)-[:DETECTS]->(Messenger)` |
| Messenger | neutrino, gamma ray, cosmic ray | `(Paper)-[:STUDIES]->(Source)` |
| Source | TXS 0506+056, Crab Nebula, GRB | `(Paper)-[:MENTIONS]->(Experiment)` (not its own data) |

Controlled vocabulary: each experiment and messenger has one canonical name plus aliases
(`"IceCube Neutrino Observatory"` → `IceCube`); the LLM output is mapped onto it.

## Plan

Steps are numbered in the order they run; each benchmark belongs to the step it measures.

| Step | What | Depth |
|---|---|---|
| 1 | Fetch INSPIRE records → `data/papers.jsonl` | simple |
| 2 | (2a) LLM extraction: Pydantic schema, JSON mode, validation + retry, vocabulary mapping, cost log. (2b) Benchmark Q1 against a **text-search baseline** (no LLM); bootstrap CIs; error analysis; choose the best model | deep |
| 3 | Load all 1,050 papers into Neo4j (Docker): extraction of the best model from step 2 (test papers reused, train papers extracted once more); INSPIRE labels kept as a property for comparison | simple |
| 4 | (4a) NL question → Cypher with schema in prompt; check, run, retry on error. (4b) Benchmark Q2 | medium |
| 5 | QLoRA (PEFT, TRL) on Qwen2.5-1.5B with silver labels: the best model's extraction of the 800 train papers (optional) | simple |
| 6 | README with results and limitations; GitHub | simple |
| 7 | Public demo (optional): Streamlit on HF Spaces, Neo4j AuraDB Free; separate LLM key with spending cap (never the university keys), read-only DB user + query timeout, keys as platform secrets | simple |

## Limitations (known so far)

- INSPIRE labels cover the paper's own experiment, not every experiment it mentions → recall is reliable,
  precision only approximate.
- Abstracts only, no full text. 32 of 1,050 abstracts contain none of their own experiment's aliases: hard or impossible to extract.
- 2/3 are conference proceedings (short, written by the collaboration); journal papers are the minority.
- Papers chosen per collaboration, so the sample is not representative of astro-ph.HE.
