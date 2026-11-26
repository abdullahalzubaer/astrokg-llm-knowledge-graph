[README](../README.md)

# How it works (start here)

The whole project end to end: what each step does, one paper followed through all steps, what is hand-made vs
automatic. Steps 3–5 are not built yet (marked *planned*).

**In one sentence:** LLMs read physics abstracts and fill a knowledge graph; people ask the graph questions in plain
language, an LLM turns them into database queries; every LLM step is measured against INSPIRE's labels.

## The five steps

| Step | Who | In → out | Status |
|---|---|---|---|
| 1 | INSPIRE API | search per experiment → 1,050 papers: title, abstract and INSPIRE's experiment label (= **the correct answer**) | done |
| 2a | **LLM** | title + abstract → JSON: experiments used / mentioned, messengers, sources; the vocabulary fixes spelling ("Fermi Large Area Telescope (LAT)" → Fermi-LAT) | done |
| 2b | script | LLM answer vs INSPIRE label → precision / recall / F1 per model, and a text search (Ctrl+F, no LLM) as baseline → choose the best model | done |
| 3 | script + Neo4j | best model's answers for all papers → knowledge graph: Paper, Experiment, Messenger, Source, connected by edges | planned |
| 4a | **LLM** | question in plain language + graph schema → Cypher query → run on the graph → answer | planned |
| 4b | script | LLM's answer vs the answer of a hand-written correct query (~25 questions) | planned |
| 5 | small LLM | QLoRA fine-tune of a 1.5B model on the step 2 answers; scored like 2b | optional |

**Why a graph?** Text search finds words in one abstract. The graph connects all papers, so it answers questions
across them: "which experiments have papers on the Crab Nebula, and how many?"

## One paper through all steps

```
Step 1   paper 2635561: "Computing sky maps using the open-source package Gammapy and MAGIC data ..."
         INSPIRE label: MAGIC

Step 2a  LLM (Claude Sonnet 5.5) answers:
         {"uses_data_from": ["MAGIC"], "mentions": ["Gammapy"],
          "messengers": ["gamma ray"], "sources": ["Crab Nebula"]}
Step 2b  MAGIC = INSPIRE's label → correct (Gammapy is software; ignored, not one of our 10)

Step 3   in the graph (planned):
         (Paper 2635561)-[:USES_DATA_FROM]->(MAGIC)
         (Paper 2635561)-[:STUDIES]->(Crab Nebula)
         (MAGIC)-[:DETECTS]->(gamma ray)                     from the vocabulary

Step 4a  question (planned): "Which experiments have papers on the Crab Nebula?"
         LLM writes:  MATCH (p:Paper)-[:STUDIES]->(:Source {name: "Crab Nebula"}),
                            (p)-[:USES_DATA_FROM]->(e:Experiment)
                      RETURN e.name, count(p)
         answer: a list of experiments with their number of papers; this paper counts for MAGIC
Step 4b  same answer as the hand-written query? → correct
```

## Manual vs automatic

| Kind | What | Files |
|---|---|---|
| People at INSPIRE | experiment labels = correct answers for step 2 | `data/papers.jsonl` (`gold_experiments`) |
| Hand-made | the 10 experiments, their other names and messengers | `vocab/experiments.yaml` |
| Hand-made | what the LLM must return, and its instructions | `src/astrokg/schema.py`, `prompts/extract_v1.md` |
| Hand-made (planned) | graph schema; ~25 questions with correct Cypher for step 4 | `RESEARCH.md`; step 4 files |
| Code (no AI) | fetch papers, fix spelling, score, build the graph | `scripts/01_fetch_inspire.py`, `src/astrokg/vocab.py`, `scripts/02b_score_extraction.py` |
| LLM | read abstracts (2a); write Cypher (4a, planned) | `scripts/02_extract.py`, models in `endpoints.yaml` |
