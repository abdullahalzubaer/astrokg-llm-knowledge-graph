# RESEARCH

## Goal

Build a small knowledge graph of astroparticle physics papers with LLMs and query it in natural language,
then measure how well different LLMs do each step: LLM-based information retrieval on a small scale.

## Questions

| # | Question | Measured by |
|---|---|---|
| Q1 | How well do LLMs extract experiments and messengers from abstracts? | precision / recall / F1 vs INSPIRE labels |
| Q2 | How well do LLMs turn natural-language questions into SPARQL? | execution accuracy on 30 questions written with Claude's help (10 easy, 10 medium, 10 hard) |
| Q3 | Does a small QLoRA fine-tuned model come close to large models on Q1? (future work) | same F1 as Q1 |

## Data (step 1)

- Source: public INSPIRE-HEP REST API (`inspirehep.net/api/literature`), no key needed.
- Checked 2026-11-25: recent astro-ph.HE papers mostly have **no** experiment labels; papers of large
  collaborations do (field `accelerator_experiments`, e.g. `ICECUBE`), plus curated keywords (`neutrino: flux`).
- Done: 105 papers each from 10 experiments (IceCube, KM3NeT, ANTARES, H.E.S.S., MAGIC, VERITAS, HAWC,
  LHAASO, Pierre Auger, Fermi-LAT), newest first since 2016 → 250 test + 800 train (random, seed 42).
- Kept only papers with an abstract of at least 50 words that INSPIRE labels with the queried experiment.
- No hand labels. Precision check instead: is each extracted name in the abstract? plus an LLM judge.

## Graph schema (step 3): RDF

**Why RDF, not Neo4j** (decided 2026-11-26): the goal is FAIR data, controlled vocabularies and semantic
enrichment; RDF, SKOS and SPARQL are the W3C standards for this. rdflib (Python) holds the graph and answers
SPARQL without a server. Cost: SPARQL queries are longer than Cypher, more room for LLM errors in step 4.

Details and decisions: [`docs/step3_graph.md`](docs/step3_graph.md). An RDF graph is a set of triples: *subject – predicate – object*, every thing named by a URI.

| Thing | URI (example) | Type |
|---|---|---|
| Paper | `https://inspirehep.net/literature/2635561` (INSPIRE's own address = global ID) | `ak:Paper` |
| Experiment | `exp:MAGIC` | `skos:Concept` |
| Messenger | `msg:gamma_ray` | `skos:Concept` |
| Source | `src:M_1` (SIMBAD's ID for the Crab Nebula) | `ak:Source` |

| Relation | Triple | From |
|---|---|---|
| uses data from | `<paper> ak:usesDataFrom exp:MAGIC` | LLM |
| mentions (not its own data) | `<paper> ak:mentions exp:Fermi-LAT` | LLM |
| studies | `<paper> ak:studies src:M_1` | LLM, name resolved by SIMBAD |
| detects | `exp:MAGIC ak:detects msg:gamma_ray` | vocabulary |
| title, year | `dcterms:title`, `dcterms:date` | INSPIRE |
| INSPIRE label (comparison only) | `<paper> ak:inspireLabel exp:MAGIC` | INSPIRE |

Only our 10 experiments; source names resolved with SIMBAD (one ID per sky object). Controlled vocabulary as SKOS: official name = `skos:prefLabel`, other names = `skos:altLabel`
(`"IceCube Neutrino Observatory"` → `IceCube`); the LLM output is mapped onto it.
`ak:` = `https://example.org/astrokg/`, `exp:` / `src:` / `msg:` = `ak:experiment/` etc. (placeholder; a real project would use a permanent address, e.g. w3id.org).

## Plan

Steps are numbered in the order they run; each benchmark belongs to the step it measures.

| Step | What | Depth |
|---|---|---|
| 1 | Fetch INSPIRE records → `data/papers.jsonl` | simple |
| 2 | (2a) LLM extraction: Pydantic schema, JSON mode, validation + retry, vocabulary mapping, cost log. (2b) Benchmark Q1 against a **text-search baseline** (no LLM); bootstrap CIs; error analysis; choose the best model | deep |
| 3 | RDF graph of all 1,050 papers with rdflib (no server): the best model's extraction from step 2, vocabulary as SKOS, INSPIRE labels kept for comparison; saved as a Turtle file | simple |
| 4 | (4a) NL question → SPARQL with schema and prefixes in the prompt; check, run, retry on error. (4b) Benchmark Q2 | medium |
| 5 | QLoRA (PEFT, TRL) on Qwen2.5-1.5B with silver labels: the best model's extraction of the 800 train papers (future work) | simple |
| 6 | README with results and limitations; GitHub | simple |
| 7 | Public demo (optional): Streamlit on HF Spaces, graph loaded from the Turtle file (no database server); separate LLM key with spending cap (never the university keys), only read-only SELECT queries, keys as platform secrets | simple |

## Limitations (known so far)

- INSPIRE labels cover the paper's own experiment, not every experiment it mentions → recall is reliable,
  precision only approximate.
- Abstracts only, no full text. 32 of 1,050 papers name none of their labelled experiments in title or abstract: hard to extract.
- 2/3 are conference proceedings (short, written by the collaboration); journal papers are the minority.
- Papers chosen per collaboration, so the sample is not representative of astro-ph.HE.
- Q2: 30 self-written test questions (written with Claude Opus 5.5 (effort high) in Claude Code, checked by an independent count; not yet by a domain expert);
  a correct query on a wrong graph fact still gives a wrong answer; names the graph lacks (typos, "M1") find nothing.
  Details: `docs/step4_questions.md`, W1–W6.
