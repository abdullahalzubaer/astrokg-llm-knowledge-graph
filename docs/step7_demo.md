[README](../README.md) · ← [Step 4: questions → SPARQL](step4_questions.md)

# Step 7: demo app

**Goal:** a web page where anyone can ask the graph in plain English, see the answer, the papers behind it and a
picture, and check the LLM's work paper by paper. Local now; public later (plan below). No new results: the app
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
| How it works | steps 1–4 in 5 lines; "Show details": each step with the Q1 and Q2 tables |
| Tech stack | each tool and what it is used for |
| Left side | what AstroKG is, the pages, the graph in numbers, the developer, "Download the graph (Turtle)" ([D7](#d7)) |

![Picture of the answer to "Which experiments have papers on the Crab Nebula?"](img/demo_graph.png)

## How it works (Ask)

```
question → LLM writes SPARQL (step 4 prompt) → checked: valid, read-only, ≤ 60 s; error → up to 2 retries   [D2]
→ answer table; empty? "Did you mean ...?"
→ papers behind the answer: papers linked to what the question names and to what the answer returns      [D4] [W1]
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

## Weaknesses

<a id="w1"></a>**W1. "Papers behind the answer" is a rule of thumb.** Exact for questions like "experiments with papers
on the Crab"; approximate for others (counts, vocabulary questions).

<a id="w2"></a>**W2. Only 588 of 1,050 abstracts are shown.** INSPIRE's terms allow republishing abstracts from
arXiv and CERN only (step 1, D12); for the others the page links to INSPIRE. The app uses only these also locally, so
it shows what the public version will. The LLM's raw answers (`runs/`) are not in git yet: without them the
inspector has no raw JSON.

<a id="w3"></a>**W3. The LLM can answer the same question differently.** E.g. gemma once read "papers on" as any link
to an experiment. The query is shown, so this is visible, not hidden.

<a id="w4"></a>**W4. Names the graph does not have** find nothing (step 4, W4); the page suggests close spellings.

---

## Public deployment plan

| Topic | Plan |
|---|---|
| Hosting | Hugging Face Spaces (free, Streamlit supported), built from the GitHub repo |
| Files | the graph, `results/`, the prompt, the 588 CC0 abstracts (step 1, D12) |
| LLM key | a separate key with a spending cap, stored as a platform secret; never the university keys |
| Model | one model, chosen by Q2 score and price |
| Cost guard | answers cached (same question, same model → no new call); a question limit per visitor |

---

## Interview

**One sentence:**
> "I built a small web app on the graph: questions in plain English become SPARQL, every answer comes with its query
> and the papers behind it, and a paper inspector shows the LLM's extraction next to INSPIRE's labels."

| Question | Answer |
|---|---|
| Why Streamlit? | Python only, one file, free hosting ([D1](#d1)) |
| Is the demo the benchmarked system? | yes, the same code and prompt as step 4 ([D2](#d2)) |
| How can a user trust an answer? | the query and the papers behind it are shown, with INSPIRE links ([D3](#d3), [D4](#d4)) |
| What if the LLM writes a harmful query? | only read-only SELECT, at most 60 s ([D9](#d9)) |
| What does it cost to run publicly? | a capped key, cached answers, a limit per visitor (plan above) |
| Weakest part? | the picture of the answer is a rule of thumb ([W1](#w1)) |

---

## Short version

**What it is:** a web page on top of the graph. You type a question; an LLM writes the database query; the page shows
the answer.

**Why trust it:** each answer comes with the query and the list of papers behind it, each linked to INSPIRE, plus a
picture of how they connect.

**What else:** explore any sky object or experiment as a network; open any paper to see what the LLM read from its
abstract next to INSPIRE's label; download the answer or the whole graph.

**In one sentence:** *step 7 makes the project usable and checkable by anyone, not only by people who know SPARQL.*
