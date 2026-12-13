[README](../README.md) · ← [Step 4: questions → SPARQL](step4_questions.md)

# Step 7: demo app

**Goal:** a web page where anyone can ask the graph in plain English, see the answer, the papers behind it and a
picture, and check the LLM's work paper by paper. Local, and public at [astrokg.streamlit.app](https://astrokg.streamlit.app/) (below). No new results: the app
shows what steps 1–4 built and measured.

`[Dn]` = design decision, `[Wn]` = weakness; all at the end.

## Tools

| What | Used for |
|---|---|
| Streamlit | the web page, in Python only ([D1](#d1)); `app.py` |
| `src/astrokg/sparql.py` | question → query → check → answer, unchanged from step 4 ([D2](#d2)) |
| `src/astrokg/view.py` (pyvis) | the pictures; shared with `scripts/visualize.py` |
| `graph/astrokg.ttl`, `results/*.csv` | the graph and the benchmark numbers, read when the page loads ([D8](#d8)) |
| `data/public/abstracts_cc0.jsonl`, step 2 run | the republishable abstracts and the LLM's raw answers for the Paper inspector ([W2](#w2)) |

## Pages

| Page | Shows |
|---|---|
| Ask | example questions or your own → answer table (CSV download), the LLM's SPARQL query, the papers behind the answer (links to INSPIRE), a picture of them ([D3](#d3)–[D5](#d5)) |
| Explore the graph | one source or experiment, its papers and what they link to, as a network |
| Paper inspector | one paper: abstract, experiments by the LLM next to INSPIRE's label, sky objects with SIMBAD links, the raw LLM answer ([D6](#d6)) |
| How it works | steps 1–4 in short, the limits, and the link to the technical report (method, benchmarks, limitations) |
| Tech stack | each tool and what it is used for |
| Left side | what AstroKG is, the pages, the graph in numbers, the developer, "Download the graph (Turtle)" ([D7](#d7)) |

![Picture of the answer to "Which experiments have papers on the Crab Nebula?"](img/demo_graph.png)

## How it works (Ask)

```
question → LLM writes SPARQL (step 4 prompt) → checked: valid, read-only, ≤ 60 s; error → up to 2 retries   [D2]
→ answer table; empty? "Did you mean ...?"
→ papers behind the answer: the papers it lists or counts, else papers linked to what the question names and returns [D4] [W1]
→ picture of those papers (≤ 150, else a note)                                                            [D5]
```

---

## Design decisions

<a id="d1"></a>**D1. Streamlit.** A Python script becomes a web page: no HTML or JavaScript, one file, free hosting.

<a id="d2"></a>**D2. Same code as step 4.** The app calls the benchmarked code (prompt, checks, retries) unchanged,
so the demo shows exactly what Q2 measured. Default model gemma4-31b-it: 30/30 in Q2 and the fastest (~2 s).

<a id="d3"></a>**D3. The query is shown.** Anyone who reads SPARQL can check how the answer came about.

<a id="d4"></a>**D4. Papers behind the answer, with INSPIRE links.** A physicist can open the papers and check the
answer; this also shows the FAIR side: every paper is a global address.

<a id="d5"></a>**D5. Pictures only up to 150 papers.** Larger networks are unreadable; the page says so instead.

<a id="d6"></a>**D6. Paper inspector.** Makes step 2 visible and honest: it shows where the LLM and INSPIRE differ,
including cases where the LLM is right and the benchmark counts it wrong (e.g. Fermi-LAT data in a MAGIC paper).

<a id="d7"></a>**D7. Downloads.** The answer as CSV, the whole graph as Turtle: open, reusable data (FAIR).

<a id="d8"></a>**D8. Minimal, numbers not typed.** Only headline numbers (no intervals, timings): detail is in the
report. All numbers are read from `results/` and the graph, so the page always matches the report.

<a id="d9"></a>**D9. Safe by design.** Only read-only queries, at most 60 s. Locally the app listens on this computer
only, because it uses the university keys.

<a id="d10"></a>**D10. One event loop for the whole app.** The LLM client keeps its connections open between
questions; with a new event loop per question they belonged to a closed loop and every second question failed
("Event loop is closed"). Abstracts are LaTeX: `~` (a space in LaTeX) is converted, else Markdown strikes text out.

<a id="d11"></a>**D11. Public mode, cost-capped.** Online (`ASTROKG_PUBLIC=1`): seven of the eight Q2 models via OpenRouter, the same versions as in the benchmark: gemma4-31b-it (default: 30/30, fastest, about $0.0002 per
question), Qwen3.6-35B (30/30, built the graph, about $0.002), Qwen3.8-27B (30/30, about $0.001), DeepSeek-V4-Flash-0731 (30/30, about $0.0002), gpt-oss-120b (27/30), Claude Sonnet 5.5 (29/30, about $0.0035, the most expensive) and Claude Haiku 5.5 (26/30, about $0.0002); Granite-4.1-3B is not on OpenRouter (added 2026-12-03, prices checked that day); one key and a $5 credit limit; valid answers cached (a repeated question costs nothing); at most 20 new questions per visitor and 300 per hour; questions up to 300
characters.

## Weaknesses

<a id="w1"></a>**W1. "Papers behind the answer" is a rule of thumb.** Exact when the answer lists papers (e.g. "which papers
use neutrino data?"), for counts of papers (the model's query is rerun with the count replaced by the list of
counted papers, e.g. 1 paper, not all 210 IceCube or KM3NeT papers) and for questions like "experiments with papers on
the Crab"; approximate for others (counts of sources, vocabulary questions).

<a id="w2"></a>**W2. Only 588 of 1,050 abstracts are shown.** INSPIRE's terms allow republishing abstracts from
arXiv and CERN only (step 1, D12); for the others the page links to INSPIRE. The app uses only these also locally, so
it shows what the public version will. Of the raw LLM answers (`runs/`, not in git) only the step 2 run of the
graph's model is committed, for the inspector.

<a id="w3"></a>**W3. The LLM can answer the same question differently.** E.g. gemma once read "papers on" as any link
to an experiment. The query is shown, so this is visible, not hidden.

<a id="w4"></a>**W4. Names the graph does not have** find nothing (step 4, W4); the page suggests close spellings.

---

## Public deployment

| Topic | How |
|---|---|
| Hosting | Streamlit Community Cloud (free), built from this GitHub repo: `app.py`, `requirements.txt` |
| Secrets | `ASTROKG_PUBLIC = "1"` and `astrokg_demo_openrouter_api`, entered in the cloud's secrets form, never in git |
| LLM key | a separate OpenRouter key with a $5 credit limit; never the university keys |
| Models | seven of the eight benchmarked models via OpenRouter, gemma4-31b-it the default; Granite is not on OpenRouter ([D11](#d11)) |
| Cost guard | answer cache, 20 questions per visitor, 300 per hour ([D11](#d11)) |

Hugging Face Spaces was the first plan, but it now needs a paid plan for Python apps.

---

## Short version

**What it is:** a web page on top of the graph. You type a question; an LLM writes the database query; the page shows
the answer.

**Why trust it:** each answer comes with the query and the list of papers behind it, each linked to INSPIRE, plus a
picture of how they connect.

**What else:** explore any sky object or experiment as a network; open any paper to see what the LLM read from its
abstract next to INSPIRE's label; download the answer or the whole graph.

**In one sentence:** *step 7 makes the project usable and checkable by anyone, not only by people who know SPARQL.*
