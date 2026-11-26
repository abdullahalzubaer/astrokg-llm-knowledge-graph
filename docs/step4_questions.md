[README](../README.md) · ← [Step 3: graph](step3_graph.md) · [Step 7: demo app](step7_demo.md) →

# Step 4: questions in plain English → SPARQL (Q2)

**Goal:** anyone can ask the graph a question in plain English; an LLM writes the database query (SPARQL), the script
runs it on the graph and shows the answer (4a). Then we measure how often each LLM writes a query that gives the
right answer (4b, research question Q2). Numbers: printed by the script; results in the report (LaTeX).

**Words used here:**
- **SPARQL** ("sparkle"): the question language for RDF graphs, like SQL for tables. A query is a pattern with blanks
  (`?paper`); the graph returns everything that fits the pattern.
- **Prompt:** the instructions plus data we send to the LLM.

`[Dn]` = design decision, `[Wn]` = weakness; all at the end.

## Tools

| What | Used for |
|---|---|
| rdflib | checks the query (is it valid SPARQL? only reading?) and runs it on `graph/astrokg.ttl` ([D3](#d3)) |
| `prompts/sparql_v1.md` | instructions + description of the graph for the LLM (versioned) ([D1](#d1)) |
| `questions/q2_v1.yaml` | 30 test questions (10 easy, 10 medium, 10 hard), each with its correct query ([D6](#d6)) |
| `scripts/04_check_questions.py` | checks every correct query against an independent count from the raw files ([D6](#d6)) |
| `endpoints.yaml`, `src/astrokg/llm.py` | the same models and routing as step 2 ([D5](#d5)) |
| `src/astrokg/sparql.py` | the shared part of 4a and 4b: prompt → LLM → check → up to two retries → run (≤ 60 s); scorer |
| `scripts/04_ask.py` | 4a: one question → query → answer table; on an empty answer, "did you mean ...?" ([W4](#w4)) |
| `scripts/04b_score_questions.py` | 4b: all models × all test questions → `results/q2_questions.csv`, `q2_per_question.csv`, `q2_errors.csv` (why each wrong answer is wrong) |

## 4a. Question → query → answer

```
send to the LLM: instructions + description of the graph + the question                  [D1] [D2]
LLM returns a SPARQL query
check it: valid SPARQL? only reading (SELECT)? runs ≤ 60 s? → if not, error back, ≤ 2 more tries [D3] [D4]
run it on the graph → table of results
```

### Worked example (the Crab)

**1. What the LLM gets** (shortened):

> This is the description is the "map" of the graph. Think of it like asking someone to search a library catalog they have never seen. You first tell them what the drawers are called and how the cards are labelled, then you ask your question.

```
The graph has papers, experiments, sources (sky objects) and messengers.
  ?paper ak:usesDataFrom ?experiment     the paper analyses this experiment's data
  ?paper ak:studies ?source              the paper studies this sky object
  ?experiment ak:detects ?messenger      e.g. MAGIC detects gamma rays
  every source and experiment has names: skos:prefLabel (main name), skos:altLabel (other names)
Experiments: exp:IceCube, exp:MAGIC, ... (all 10)
Find a source by its name, ignoring upper/lower case.
+ 3 example questions with their queries (not from the test set)

Question: Which experiments have papers on the Crab Nebula?
```

**2. What the LLM should write**, line by line:
```sparql
SELECT ?exp (COUNT(?paper) AS ?n) WHERE {          # give me: experiment, number of papers
  ?src skos:prefLabel|skos:altLabel ?name .          # look at the names of all sources ...
  FILTER(LCASE(STR(?name)) = "crab nebula")          # ... keep the one called "crab nebula"
  ?paper ak:studies ?src ;                           # papers that study that source
         ak:usesDataFrom ?exp .                      # and the experiment whose data they use
} GROUP BY ?exp ORDER BY DESC(?n)                    # one row per experiment, most papers first
```

**3. Answer:** a table with one row per experiment and its number of Crab papers (MAGIC, LHAASO, …).

## 4b. Benchmark (Q2): does the LLM's query give the right answer?

```
for each model:                                                         [D5]
  for each test question:                                               [D6]
    4a → the LLM's answer (empty if all 3 tries fail)
    compare with the answer of the hand-written correct query           [D7] [D8]
  share of questions answered correctly, overall and per level; also: valid queries, retries, seconds   [D9]
write results/q2_questions.csv
```

### How scoring works

We do not compare the **queries** (the same question can be written in many ways); we **run** both and compare the
**answers**. This is called *execution accuracy* ([D8](#d8)).

| LLM's query | Answer | Scored |
|---|---|---|
| uses `exp:MAGIC` directly instead of the name filter, otherwise the same | same table | **right**: different query, same answer |
| uses `ak:mentions` instead of `ak:usesDataFrom` | other experiments, other counts | **wrong** |
| SPARQL with a typo, 3 times | no answer | **wrong** (and counted as invalid) |

### Example test questions (from `questions/q2_v1.yaml`)

| # | Level | Question | What it tests |
|---|---|---|---|
| q01 | easy | How many papers use IceCube data? | count |
| q05 | easy | Which experiments detect neutrinos? | vocabulary link (`ak:detects`) |
| q12 | medium | Which experiments' data are used in papers on the Crab? | find a source by another name |
| q16 | medium | How many papers using KM3NeT data were published in each year? | dates, grouping |
| q24 | hard | Which 5 sources are studied in the most papers that use data from a gamma-ray experiment? | two links + top list |
| q26 | hard | Which sources are studied both in papers using data from a neutrino experiment and in papers using data from a gamma-ray experiment? | joins two paths (the graph's strength) |

---

## Design decisions

<a id="d1"></a>**D1. The LLM gets a description of the graph, not the graph.** The graph (1,800 nodes) is too large
for a prompt and the LLM only needs its *shape*: the kinds of things, the links, the 10 experiment names, the
prefixes. Plus 3 example questions with queries (few-shot), which show the style; none is a test question. It also
asks for only the columns the question asks for ([W2](#w2)).

<a id="d2"></a>**D2. Sky objects are found by name, not by address.** The LLM cannot know that the Crab Nebula is
`src:M_1` (SIMBAD's ID). So it matches the names stored in step 3 ("Crab Nebula", "Crab", "Crab nebula"), ignoring
case. Experiments have only 10 names, so they are listed and used directly (`exp:MAGIC`).

<a id="d3"></a>**D3. Only reading queries.** Before running, rdflib parses the query; anything that is not a `SELECT`
(e.g. delete or insert) is refused. The graph cannot be changed by an LLM, which also matters for the public demo
(step 7).

<a id="d4"></a>**D4. Up to two retries with the error message, as in step 2.** Invalid SPARQL, not a SELECT, or
running longer than 60 s → the error is sent back and the LLM tries again (at most 3 calls). Only errors trigger a
retry, never a wrong or empty answer: the script cannot know it in 4a, and in 4b it would be cheating. The share of
questions that needed a retry is reported. The query runs in a separate process that is stopped after 60 s.

<a id="d5"></a>**D5. Same models as step 2, free ones first.** So Q1 and Q2 compare the same models. Temperature 0
where allowed. The paid Claude models only with approval.

<a id="d6"></a>**D6. 30 hand-written test questions, frozen before any LLM sees them.** 10 per level, by a fixed rule.
Hurdles: finding a source by name, counting per group, excluding something, a top list, going on from a paper's
experiment to its messenger. Easy = none, medium = one, hard = two or more, or a hard pattern (two chains of links that
must meet, "not" / "no", "at least N"). Scores per level show *where* models fail. Each correct query is checked three
ways: it runs and gives a non-empty answer (an empty answer would also be "matched" by a broken query); its answer
equals a second count in plain Python from the raw files, without graph or SPARQL; a few answers are read against the
paper titles. Top lists have no tie at the cut. Written first and versioned (`q2_v1.yaml`), so the questions are not
adjusted to what the LLMs do well (step 2, W2). The owner checks them before the first run.

<a id="d7"></a>**D7. The correct answer comes from the same graph.** The hand-written query runs on the same file.
Q2 thus measures only *query writing*; whether the graph's facts are true is Q1's job.

<a id="d8"></a>**D8. Execution accuracy.** Both answers are compared as sets of rows: row order
and column order and names ignored (a top list is judged by *which* items are in it), numbers must match exactly
(114 = "114"). An experiment or source counts the same whether returned as its address (`src:M_1`) or by one of its
names ("Crab Nebula"); returned as both in one row, it counts once. Tested before the model runs: 11 different but
correct queries were scored right, 6 wrong ones wrong. Also: a 95% interval per model (bootstrap over the questions).

<a id="d9"></a>**D9. Also reported:** valid queries (no error), retries, seconds per question. A model with good
answers but many retries is slower and costs more.

## Weaknesses

<a id="w1"></a>**W1. Our own 30 questions.** They test what we thought of, and 30 is small: enough for a ranking, not
for fine differences. Public benchmarks (QALD, LC-QuAD, SciQA) are written for other graphs, so their queries do not
run on ours. Fix with more time: as LC-QuAD and SciQA did, write a few question templates and let a script fill in
sources and experiments (~100 questions).

<a id="w2"></a>**W2. Strict scoring.** An answer with an extra column (names *and* counts when only names were asked)
counts as wrong, though a person would accept it. The prompt asks for only the columns asked for, so all models get
the same warning. (The same thing twice, an experiment as address and name, is not an extra column: [D8](#d8).)

<a id="w3"></a>**W3. Right query, wrong fact.** A correct query on a graph with a wrong fact (step 3, W1–W5) gives a
wrong answer; Q2 does not see this ([D7](#d7)).

<a id="w4"></a>**W4. Names the graph does not have.** A typo ("Crabb Nebula") or another name ("M1": the LLM never
wrote it in step 3, so the graph does not have it) finds nothing. Experiments are safe: all 10 are in the prompt, so
the LLM picks the closest ("IcwCube" → `exp:IceCube`); the ~1,000 source names are not. Now: on an empty answer,
`04_ask.py` compares the names the query searched for with the graph's names by spelling, without an LLM, and
suggests the closest ("Did you mean: Crab Nebula?"). It cannot know other names: for "M1" it suggests M31, a
different galaxy. The LLM is not asked to fix names itself: it would silently change the question, and for rare
objects it may guess wrong. Fix with more time, *entity linking* (the standard step in question answering over
graphs): before the LLM, match the question's names against the graph's names and SIMBAD, tell the LLM which source
is meant, and show the match to the user. That changes the prompt, so the benchmark gets a new version.

<a id="w5"></a>**W5. Prompt written by us.** The 3 examples steer the LLM's style; users who ask very differently may
get worse queries.

<a id="w6"></a>**W6. Test written with an LLM's help.** The questions and correct queries are written with Claude, and two
tested models are Claude models; the test may follow Claude's style. Mitigation: the owner checks every question
before any model runs, every correct query is run and its answer read, all models get the same prompt, and the
report says so. This is not "LLM as a judge": the LLM sets the test once; the scoring is a script ([D8](#d8)).

---

## Interview

**One sentence:**
> "Users ask in plain English; an LLM writes SPARQL over the knowledge graph, and I measured execution accuracy of
> several LLMs on hand-written questions with reference queries."

| Question | Answer |
|---|---|
| Why not let the LLM answer from the abstracts directly? | it cannot count or join over 1,050 papers reliably; the query is exact and checkable |
| How do you score a query? | run it and the correct query, compare the answers (execution accuracy) ([D8](#d8)) |
| How does the LLM know the graph? | a short description of its shape + 3 examples, not the data ([D1](#d1)) |
| How does it find "the Crab"? | by the names stored in the graph, case ignored ([D2](#d2)) |
| Is it safe to let an LLM query your database? | only SELECT queries are run; checked before running ([D3](#d3)) |
| Weakest part? | few, self-written questions ([W1](#w1)); graph errors pass through ([W3](#w3)) |

---

## Short version

**The problem:** the graph can answer questions, but only in SPARQL, a query language most physicists do not know.

**What step 4 does:** you type a question in English; the LLM translates it into SPARQL; the script runs it on
the graph and shows the answer. Like a translator between you and the database.

**How the LLM knows what to write:** it never sees the data, only a short description of the graph (what kinds of
things and links exist) and 3 examples. Sky objects it finds by their names ("Crab Nebula"), because it cannot know
the graph's internal address for them.

**Safety:** only reading queries are run; the LLM cannot change the graph.

**How we check it (Q2):** 30 test questions (10 easy, 10 medium, 10 hard), each with a correct query written by hand. We run the LLM's query
and the correct one and compare the **answers**, not the query text. Several LLMs, same as in step 2.

**Limits:** few questions, written by us; if the graph has a wrong fact, a perfect query still gives a wrong answer.

**In one sentence:** *step 4 lets people ask the graph in plain English, and measures how often each LLM's query gets
the right answer.*
