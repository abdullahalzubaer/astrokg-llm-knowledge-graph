[README](../README.md)

# How it works (start here)

The whole project end to end: what each step does, one paper followed through all steps, what is hand-made vs
automatic. Step 5 (optional) is not built yet.

**In one sentence:** LLMs read physics abstracts and fill a knowledge graph; people ask the graph questions in plain
language, an LLM turns them into database queries; every LLM step is measured against INSPIRE's labels.

## The five steps

| Step | Who | In → out | Status |
|---|---|---|---|
| 1 | INSPIRE API | search per experiment → 1,050 papers: title, abstract and INSPIRE's experiment label (= **the correct answer**) | done |
| 2a | **LLM** | title + abstract → JSON: experiments used / mentioned, messengers, sources; the vocabulary fixes spelling ("Fermi Large Area Telescope (LAT)" → Fermi-LAT) | done |
| 2b | script | LLM answer vs INSPIRE label → precision / recall / F1 per model, and a text search (Ctrl+F, no LLM) as baseline → choose the best model | done |
| 3 | script (rdflib) | best model's answers for all papers → RDF knowledge graph: facts as triples (Paper, Experiment, Messenger, Source); vocabulary as SKOS | done |
| 4a | **LLM** | question in plain language + description of the graph → SPARQL query → run on the graph → answer | done |
| 4b | script | LLM's answer vs the answer of a hand-written correct query (30 questions, 8 models) | done |
| 5 | small LLM | QLoRA fine-tune of a 1.5B model on the step 2 answers; scored like 2b | optional |

**Why an LLM and a graph, not text search?** Text search plus a little code can count names, but:

| | Text search | LLM + graph |
|---|---|---|
| "consistent with earlier Fermi-LAT results" in an IceCube paper | counts Fermi-LAT (a mention) | Fermi-LAT under `mentions`, only IceCube under `uses_data_from` |
| facts not written word for word ("Crab" / "Crab pulsar wind nebula"; "TeV emission" = gamma rays) | misses or splits them | one name, one node |
| questions joining facts ("sources studied by a neutrino *and* a gamma-ray experiment") | new code per question | one SPARQL query |

Limit: the graph is only as good as the extraction, so step 2b measures the LLMs against text search instead of
assuming they are better.

## One paper through all steps

```
Step 1   paper 2635561: "Computing sky maps using the open-source package Gammapy and MAGIC data ..."
         INSPIRE label: MAGIC

Step 2a  LLM (Claude Sonnet 5.5) answers:
         {"uses_data_from": ["MAGIC"], "mentions": ["Gammapy"],
          "messengers": ["gamma ray"], "sources": ["Crab Nebula"]}
Step 2b  MAGIC = INSPIRE's label → correct (Gammapy is software; ignored, not one of our 10)

Step 3   in the graph, as triples: subject  predicate  object
         paper:2635561  ak:usesDataFrom  exp:MAGIC
         paper:2635561  ak:studies       src:M_1              SIMBAD's ID for "Crab Nebula"
         exp:MAGIC      ak:detects       msg:gamma_ray        from the vocabulary

Step 4a  question: "Which experiments have papers on the Crab Nebula?"
         LLM (Qwen3.6) writes:  SELECT DISTINCT ?e WHERE {
                                  ?s skos:prefLabel|skos:altLabel ?l .
                                  FILTER(LCASE(STR(?l)) = "crab nebula")      find the source by its name
                                  ?p ak:studies ?s ; ak:usesDataFrom ?e }
         answer: 8 experiments (MAGIC, LHAASO, Fermi-LAT, ...); this paper is one of MAGIC's
Step 4b  same answer as the hand-written query? → correct
```

## Manual vs automatic

| Kind | What | Files |
|---|---|---|
| People at INSPIRE | experiment labels = correct answers for step 2 | `data/papers.jsonl` (`gold_experiments`) |
| Hand-made | the 10 experiments, their other names and messengers | `vocab/experiments.yaml` |
| Hand-made | what the LLM must return, and its instructions | `src/astrokg/schema.py`, `prompts/extract_v1.md` |
| Hand-made | graph schema; the step 4 prompt; 30 questions with correct SPARQL | `RESEARCH.md`; `prompts/sparql_v1.md`; `questions/q2_v1.yaml` |
| Code (no AI) | fetch papers, fix spelling, score, build the graph (source names via SIMBAD), check and run queries, score Q2 | `scripts/01_fetch_inspire.py`, `src/astrokg/vocab.py`, `scripts/02b_score_extraction.py`, `scripts/03_build_graph.py`, `src/astrokg/sparql.py`, `scripts/04b_score_questions.py` |
| LLM | read abstracts (2a); write SPARQL (4a) | `scripts/02_extract.py`, `scripts/04_ask.py`, models in `endpoints.yaml` |
