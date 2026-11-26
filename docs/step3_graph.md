[README](../README.md) · ← [Step 2: extraction + benchmark](step2_extraction.md) · [Step 4: questions → SPARQL](step4_questions.md) →

# Step 3: RDF knowledge graph

**Goal:** put the best model's answers for all 1,050 papers into one RDF graph, so facts from different papers
connect and can be asked with SPARQL (step 4). Counts: printed by the script; results in the report.

`[Dn]` = design decision, `[Wn]` = weakness; all at the end.

## Tools

| What | Used for |
|---|---|
| rdflib (Python) | holds the graph in memory, answers SPARQL, saves Turtle; no server ([D1](#d1)) |
| `runs/extract/extract_v1/Qwen__Qwen3.6-35B-A3B-FP8.jsonl` | input: Qwen3.6's answers for all papers ([D2](#d2)) |
| `vocab/experiments.yaml` | experiments, their other names and messengers → SKOS ([D4](#d4)) |
| SIMBAD name resolver (CDS Strasbourg; public, no key) | one ID per sky object: "Crab", "Crab Nebula", "M1" → M 1 ([D7](#d7)) |
| `scripts/03_build_graph.py` | the whole step, one script; output `graph/astrokg.ttl` (no API keys, free) |
| `scripts/query.py` | ask the graph a SPARQL query by hand, prints a table; no argument = the Crab example |
| `scripts/visualize.py` (pyvis) | interactive picture of one source or experiment, its papers and their links → `graph/views/<name>.html`; only a part, the whole graph (~1,800 nodes) is unreadable |

## RDF in two lines

Every fact is a **triple**: *subject – predicate – object*. Every thing is named by a **URI** (a web address). The
graph is the set of all triples; two facts about the same URI are connected automatically.

## How it works

```
add the vocabulary as SKOS: one URI per experiment and messenger, names, ak:detects      [D4]
for each of the 1,050 papers:                                                           [D2]
  <paper> is an ak:Paper; title; year                                                   [D3]
  <paper> ak:inspireLabel <experiment>          INSPIRE's label, for comparison only     [D6]
  LLM call failed? → nothing more for this paper                                         [W3]
  uses_data_from → map onto the vocabulary, drop names outside our 10 → <paper> ak:usesDataFrom <experiment>  [D5]
  mentions       → the same                                           → <paper> ak:mentions <experiment>
  sources        → look up in SIMBAD (cached) → <paper> ak:studies <source>               [D7] [W1]
save graph/astrokg.ttl; print counts (papers per experiment, most studied sources)       [D9]
```

## One paper → triples

Qwen3.6's answer for paper 2635561: `{"uses_data_from": ["MAGIC"], "sources": ["Crab Nebula"], ...}` becomes
(Turtle, the text format for RDF):

```turtle
@prefix ak:      <https://example.org/astrokg/> .
@prefix exp:     <https://example.org/astrokg/experiment/> .
@prefix src:     <https://example.org/astrokg/source/> .
@prefix msg:     <https://example.org/astrokg/messenger/> .
@prefix paper:   <https://inspirehep.net/literature/> .
@prefix skos:    <http://www.w3.org/2004/02/skos/core#> .
@prefix rdfs:    <http://www.w3.org/2000/01/rdf-schema#> .
@prefix dcterms: <http://purl.org/dc/terms/> .

paper:2635561  a ak:Paper ;
    dcterms:title    "Computing sky maps using the open-source package Gammapy and MAGIC data ..." ;
    ak:usesDataFrom  exp:MAGIC ;
    ak:studies       src:M_1 ;
    ak:inspireLabel  exp:MAGIC .

exp:MAGIC  a skos:Concept ;                        # from the vocabulary, once
    skos:prefLabel  "MAGIC" ;
    skos:altLabel   "MAGIC telescopes" ;
    ak:detects      msg:gamma_ray .

src:M_1  a ak:Source ;                             # one node per SIMBAD object (M 1 = the Crab Nebula)
    skos:prefLabel  "Crab Nebula" ;                # the spelling the LLM used most
    skos:altLabel   "Crab", "Crab nebula" ;        # the other spellings it used
    rdfs:seeAlso    <https://simbad.cds.unistra.fr/simbad/sim-id?Ident=M%201> .
```

Every paper whose answer says "Crab", "Crab Nebula" or "M1" points to `src:M_1` and shares that node with this one.

---

## Design decisions

<a id="d1"></a>**D1. RDF with rdflib, not Neo4j.** The posting asks for FAIR data, controlled vocabularies and
semantic enrichment; RDF, SKOS and SPARQL are the W3C standards for this. rdflib is a Python library: no database
server, no Docker. Cost: SPARQL is longer than Neo4j's Cypher, so step 4 gives the LLM more room for errors.

<a id="d2"></a>**D2. All 1,050 papers, all by Qwen3.6.** The best model from step 2. Test answers come from the step 2
benchmark run, train answers from its train run. Test papers may be in the graph: it is not training data.

<a id="d3"></a>**D3. URIs.** A paper is named by its INSPIRE address (`https://inspirehep.net/literature/2635561`):
a global ID that anyone can look up and other datasets can link to. Our own things (experiments, sources,
messengers) get URIs under `https://example.org/astrokg/` ([W4](#w4)); spaces become `_`. Experiments drop dots
(H.E.S.S. → `exp:HESS`): in SPARQL a final dot ends the line, so `exp:H.E.S.S.` would silently match nothing. Source
URIs keep every other character (encoded), so two different names never share a URI by accident.

<a id="d4"></a>**D4. Vocabulary as SKOS.** `vocab/experiments.yaml` maps 1:1: official name = `skos:prefLabel`,
other names = `skos:altLabel`, messengers = SKOS concepts too. `ak:detects` comes from the vocabulary (hand-made),
not from the LLM.

<a id="d5"></a>**D5. Only our 10 experiments.** Names outside the vocabulary (Swift, XMM-Newton, IXPE, …) are dropped.
Every experiment fact in the graph was measured in step 2, and no vocabulary is built from our own outputs (step 2,
W2). INSPIRE's experiment database is no reliable lookup: "XMM" finds "XMM Cluster Survey" first; IXPE is
missing ([W6](#w6)).

<a id="d6"></a>**D6. INSPIRE's label as its own predicate** (`ak:inspireLabel`), never mixed with the LLM's facts.
The graph can then show where LLM and INSPIRE disagree.

<a id="d7"></a>**D7. Source names via SIMBAD.** SIMBAD (CDS Strasbourg) is the astronomers' public catalog of sky
objects; it maps every name of an object to one ID: "Crab", "Crab Nebula", "M1" → M 1, while "Crab pulsar" is
correctly a different object. Domain knowledge we lack, from an external source, not built from our outputs. One
lookup per distinct name, saved to `graph/simbad_cache.json` so a rerun gives the same graph. The node is named
after SIMBAD's main ID (`M   1` → `src:M_1`), labelled with the spelling the LLM used most. Names SIMBAD does
not know stay as written, case ignored ([W1](#w1)).

<a id="d8"></a>**D8. The LLM's per-paper messengers are not stored.** A paper's messenger follows from its
experiment (`ak:detects`, hand-made), which is more reliable than the LLM's list (the loop in step 2, W1).

<a id="d9"></a>**D9. Saved as one Turtle file.** Readable text; any RDF tool loads it; step 4 and the demo load the
file instead of a database.

## Weaknesses

<a id="w1"></a>**W1. Not every source resolves, and a few resolve wrongly.** Classes ("blazars", "blazar") and nicknames
("BOAT GRB" = GRB 221009A) are not SIMBAD names; they stay as written, so some still appear twice. A hand check of
all resolved names found 3 wrong: "BL Lacs" (a class) → the single object BL Lac; "Sculptor galaxy" (NGC 253) →
the Sculptor dwarf galaxy; "Sgr A" (a cloud complex) → Sgr A\* (11/2026).

<a id="w2"></a>**W2. The facts are machine-made.** The graph is exactly as good as the extraction measured in step 2.

<a id="w3"></a>**W3. Failed calls.** 4 papers have no LLM answer (time-outs): only title, year and INSPIRE label.

<a id="w4"></a>**W4. Placeholder namespace.** Our URIs (`example.org`) do not resolve; a real project would use a
permanent address (e.g. w3id.org) and reuse existing vocabularies where they exist, instead of its own predicates.

<a id="w5"></a>**W5. "Studies" is sometimes "uses as a reference".** The Crab is the standard candle of gamma-ray
astronomy; many papers name it only as a reference (brightness in "Crab units"), yet get `ak:studies`.

<a id="w6"></a>**W6. Other instruments are lost** ([D5](#d5)), e.g. that a MAGIC paper also used Swift data. With more
time: match these names against INSPIRE's experiment database and check the matches by hand.

---

## Interview

**One sentence:**
> "I built the knowledge graph in RDF, with papers identified by their INSPIRE URIs and the controlled vocabulary in
> SKOS, so the data is FAIR and linkable; its quality equals the measured extraction quality."

| Question | Answer |
|---|---|
| Why RDF, not Neo4j? | FAIR, W3C standards, the posting's controlled vocabularies; no server ([D1](#d1)) |
| What is a triple, a URI? | subject – predicate – object; a URI is a global name (web address) for a thing |
| How do you avoid two nodes for one experiment? | the vocabulary: every spelling maps to one URI ([D4](#d4)) |
| And for sources (Crab, Crab Nebula, M1)? | SIMBAD, the astronomers' catalog: one ID per object, external ([D7](#d7)) |
| Why not Swift, XMM-Newton? | only the 10 experiments measured in step 2; no vocabulary tuned to our outputs ([D5](#d5)) |
| How is it FAIR? | global URIs (INSPIRE), standard formats (RDF, SKOS, Turtle), the file can be reused by anyone ([D3](#d3)) |
| How good is the graph? | as good as step 2's extraction ([W2](#w2)); weakest part: sources ([W1](#w1), [W5](#w5)) |

---

## Short version

**Where we are:** after step 2, each paper has a small answer from the LLM:

```
paper 2635561:  uses MAGIC,  studies "Crab Nebula"
paper 1919214:  uses HAWC,   studies "Crab"
```

1,050 separate notes; nothing connects them yet.

**What step 3 does:** it joins all notes into **one network** (the graph).

**1. Each fact becomes a small sentence of 3 parts** (a triple):

```
paper 2635561   uses     MAGIC
paper 2635561   studies  Crab Nebula
paper 1919214   uses     HAWC
paper 1919214   studies  Crab Nebula      ← after SIMBAD (the LLM wrote "Crab")
MAGIC           detects  gamma rays       ← from our hand-made list
```

**2. Same thing = same dot.** Both papers point to **the same** "Crab Nebula" dot; that connects them:

```
MAGIC ── paper 2635561 ──┐
                         ├── Crab Nebula
HAWC  ── paper 1919214 ──┘
```

Now the network "knows" that MAGIC and HAWC both have Crab papers.

**3. Three helpers make sure one thing gets one dot:**

| Thing | Helper | Example |
|---|---|---|
| Experiments | our list of 10 (step 1) | "MAGIC telescopes" → MAGIC |
| Sky objects | SIMBAD, the astronomers' catalog | "Crab", "Crab Nebula", "M1" → one Crab dot |
| Papers | INSPIRE's web address | paper 2635561 = inspirehep.net/literature/2635561 |

**4. Two rules keep it clean:** only our 10 experiments go in (Swift etc. were never checked); INSPIRE's label is
kept separately, only for comparison.

**5. Saved as one text file** (`.ttl`); step 4 asks it questions.

**Why RDF:** the official standard format for such networks. Every dot has a worldwide address, so others can link
to our data; that is what "FAIR" in the posting means.

**Limits:** only as good as the LLM's answers; some names SIMBAD does not know ("blazars"); sometimes a paper only
uses the Crab as a reference, but we record "studies".

**In one sentence:** *step 3 turns 1,050 separate LLM answers into one network where the same experiment or sky
object is always the same dot, so facts from different papers connect.*
