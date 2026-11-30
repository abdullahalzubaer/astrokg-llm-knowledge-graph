"""AstroKG demo: ask the knowledge graph in plain English, and explore it as a picture (step 7).

Page "Ask": an LLM writes a SPARQL query (step 4a: prompts/sparql_v1.md, checked, read-only, at most 60 s), the
graph answers; shown with the query, the papers behind the answer and their picture. Page "Explore": one source or
experiment with its papers. Page "Paper inspector": one paper, LLM vs INSPIRE. Page "How it works": short, or in detail with the benchmark numbers from results/. Page "Tech stack".
The graph is the Turtle file from step 3; no database server.

    .venv/bin/streamlit run app.py

Public mode (ASTROKG_PUBLIC=1, a secret on Streamlit Community Cloud, or a line in .env): three models via OpenRouter
with their own capped key, answers cached, a question limit per visitor and per hour (docs/step7_demo.md, D11).
"""

import asyncio
import json
import os
import re
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))              # runs without `pip install -e .` (the cloud)

import pandas as pd
import streamlit as st
import yaml
from dotenv import load_dotenv
from rdflib import Literal, URIRef
from rdflib import RDFS
from rdflib.namespace import DCTERMS

from astrokg.llm import ROOT, list_models
from astrokg.sparql import ask, build_agent, is_empty, load_graph, suggest_names
from astrokg.view import (AK, MAX_PAPERS, answer_picture, kind, label, legend_html, neighbourhood,
                          papers_behind)

DEVELOPER = "Abdullah Al Zubaer"
DEFAULT_MODEL = "gemma4-31b-it"                                      # 30/30 in Q2 and the fastest (~2 s)
load_dotenv(ROOT / ".env")                                           # keys and ASTROKG_PUBLIC, if there is a .env
PUBLIC = os.environ.get("ASTROKG_PUBLIC") == "1"                     # the online demo, or a clone with an OpenRouter key
# public models: Q2 models via OpenRouter, demo key ($5 cap); the first is the default
PUBLIC_MODELS = ["gemma4-31b-it-openrouter", "qwen3.6-35b-a3b-openrouter", "gpt-oss-120b-openrouter"]
MAX_PER_VISITOR, MAX_PER_HOUR, MAX_CHARS = 20, 300, 300
EXAMPLES = [
    "Which experiments have papers on the Crab Nebula?",
    "How many papers using KM3NeT data were published in each year?",
    "Which other experiments are mentioned in papers that use IceCube data?",
    "Which sources are studied in papers using both MAGIC and Fermi-LAT data?",
]

st.set_page_config(page_title="AstroKG", page_icon="✦", layout="wide")


@st.cache_resource
def graph():
    return load_graph()


@st.cache_resource
def agent(model: str):
    return build_agent(model, graph())


@st.cache_resource
def event_loop():
    """One event loop for the whole app, running in its own thread. The LLM client keeps its connections open between
    questions; with a new loop per question (asyncio.run) they would belong to a closed loop: "Event loop is closed"."""
    loop = asyncio.new_event_loop()
    threading.Thread(target=loop.run_forever, daemon=True).start()
    return loop


@st.cache_resource
def answers() -> dict:
    """Valid answers by (model, question), shared by all visitors: a repeated question (or a page rerun) costs no call."""
    return {}


@st.cache_resource
def hour_count() -> dict:
    """Questions sent to the LLM in the current hour, all visitors together."""
    return {"hour": None, "n": 0}


def limit_reached(question: str) -> str | None:
    """Public mode only: a reason to refuse a new LLM call, or None (and the call is counted)."""
    if len(question) > MAX_CHARS:
        return f"Please keep the question under {MAX_CHARS} characters."
    asked = st.session_state.get("asked", 0)
    if asked >= MAX_PER_VISITOR:
        return (f"This public demo answers {MAX_PER_VISITOR} new questions per visitor, because each one is a paid LLM "
                "call. The examples still work, and the code runs locally (see GitHub).")
    count, hour = hour_count(), int(time.time() // 3600)
    if count["hour"] != hour:
        count.update(hour=hour, n=0)
    if count["n"] >= MAX_PER_HOUR:
        return "The demo has reached its limit for this hour; please try again later."
    count["n"] += 1
    st.session_state.asked = asked + 1
    return None


def cell(v, g) -> str | int:
    """A value for the table: names instead of addresses, numbers as numbers."""
    if isinstance(v, URIRef):
        return label(g, v)
    if isinstance(v, Literal) and isinstance(v.toPython(), int):
        return v.toPython()
    return "" if v is None else str(v)


def paper_table(papers, g) -> pd.DataFrame:
    return pd.DataFrame([{"year": str(g.value(p, DCTERMS.date)), "title": str(g.value(p, DCTERMS.title)),
                          "INSPIRE": str(p)} for p in papers]).sort_values("year", ascending=False)


def show_picture(html: str, height: int = 620):
    st.caption(f"{legend_html()} &nbsp;·&nbsp; drag, zoom, hover a paper for its title", unsafe_allow_html=True)
    st.iframe(html, height=height)                                   # pyvis page, built from graph data only


def latex_text(text: str) -> str:
    """INSPIRE text (LaTeX) for Markdown: formulas ($...$) are kept and rendered; outside them "~" (LaTeX's
    non-breaking space) becomes a space, \\textit{X} becomes X, and * and _ are escaped (else: strikethrough, italics)."""
    parts = re.split(r"(\$[^$]*\$)", text)
    for i in range(0, len(parts), 2):                                # even parts: outside formulas
        s = re.sub(r"\\(?:textit|emph|textbf|textrm)\{([^{}]*)\}", r"\1", parts[i]).replace("~", " ")
        parts[i] = s.replace("*", "\\*").replace("_", "\\_")
    return "".join(parts)


@st.cache_data
def raw_files() -> tuple[dict, dict]:
    """The republishable abstracts (CC0: arXiv, CERN; scripts/06_public_abstracts.py) and the LLM's raw answers
    (step 2 run), if present; {} otherwise. Only CC0 abstracts, also locally: the page shows what the public one does."""
    papers_file = ROOT / "data" / "public" / "abstracts_cc0.jsonl"
    run_file = ROOT / "runs" / "extract" / "extract_v1" / "Qwen__Qwen3.6-35B-A3B-FP8.jsonl"
    papers = {p["inspire_id"]: p for p in map(json.loads, papers_file.read_text().splitlines())} \
        if papers_file.exists() else {}
    answers = {}
    if run_file.exists():
        for line in run_file.read_text().splitlines():
            r = json.loads(line)
            answers[r["inspire_id"]] = r                             # last line per paper
    return papers, answers


def short(model: str) -> str:
    return model.split("/")[-1]


g = graph()
n_papers = sum(1 for _ in g.subjects(None, AK.Paper))


def ask_page():
    st.header("Ask")
    st.write(f"Ask {n_papers:,} astroparticle physics papers (INSPIRE-HEP) in plain English. An LLM read every "
             "abstract and built a knowledge graph; another LLM turns your question into a database query (SPARQL).")
    cols = st.columns(len(EXAMPLES))
    for col, example in zip(cols, EXAMPLES):
        if col.button(example, width="stretch"):
            st.session_state.question = example
    question = st.text_input("Your question", key="question",
                             placeholder="e.g. Which experiments have papers on the Crab Nebula?")
    if PUBLIC:
        model = st.selectbox("Model", PUBLIC_MODELS, format_func=lambda m: m.removesuffix("-openrouter"))
    else:
        models = list_models()
        model = st.selectbox("Model", models, index=models.index(DEFAULT_MODEL))

    if question:
        key = (model, question.strip())
        row = answers().get(key)
        if row is None:
            if PUBLIC and (reason := limit_reached(question)):
                st.warning(reason)
                return
            with st.spinner(f"{model} writes the query …"):
                row = asyncio.run_coroutine_threadsafe(ask(agent(model), question), event_loop()).result()
            if row["ok"]:
                answers()[key] = row
        if not row["ok"]:
            st.error(f"No valid query after {row['requests']} tries: {row['error']}")
        else:
            st.subheader("Answer")
            answer = pd.DataFrame([[cell(v, g) for v in r] for r in row["rows"]], columns=row["vars"])
            st.dataframe(answer, hide_index=True)
            st.download_button("Download answer (CSV)", answer.to_csv(index=False), "astrokg_answer.csv",
                               "text/csv", icon=":material/download:")
            if is_empty(row["rows"]):
                for name, close in suggest_names(row["query"], g).items():
                    st.warning(f'The graph has no name "{name}".'
                               + (f" Did you mean: {', '.join(close)}?" if close else ""))
        with st.expander(f"SPARQL query by {model} ({row['seconds']} s, {row['retries']} retries)"):
            st.code(row["query"], language="sparql")

        if row["ok"] and not is_empty(row["rows"]):
            papers, nodes, links = papers_behind(row["query"], row["rows"], g)
            if papers:
                with st.expander(f"Papers behind the answer ({len(papers)})"):
                    st.dataframe(paper_table(papers, g), hide_index=True,
                                 column_config={"INSPIRE": st.column_config.LinkColumn(display_text="click to open")})
                st.subheader("Picture of the answer")
                if len(papers) <= MAX_PAPERS:
                    st.caption("The papers that link what the question names to what the answer returns.")
                    show_picture(answer_picture(g, papers, nodes, links))
                else:
                    st.info(f"{len(papers)} papers: too many to draw. Try Explore the graph, or a narrower question.")


def explore_page():
    st.header("Explore the graph")
    counts = {}
    for pred in (AK.studies, AK.usesDataFrom):
        for _, node in g.subject_objects(pred):
            counts[node] = counts.get(node, 0) + 1
    options = sorted(counts, key=lambda n: (-counts[n], label(g, n)))
    names = {n: f"{label(g, n)} ({kind(g, n)}, {counts[n]} papers)" for n in options}
    crab = next(n for n in options if label(g, n) == "Crab Nebula")
    centre = st.selectbox("Source or experiment", options, index=options.index(crab), format_func=names.get)
    html, papers = neighbourhood(g, centre)
    st.caption("A source: its papers and the experiments whose data they use. An experiment: its papers and the "
               "sources they study.")
    show_picture(html)


def about_page():
    st.header("How it works")
    detailed = st.toggle("Show details", value=False)
    if not detailed:
        st.markdown(f"""
1. **Papers:** {n_papers:,} papers of 10 experiments from INSPIRE-HEP, with INSPIRE's experiment labels.
2. **Extraction:** an LLM reads each title and abstract and returns, as validated JSON, the experiments whose data
   the paper uses, those it only mentions, and the sources it studies.
3. **Graph:** the answers become one RDF knowledge graph; the same experiment or sky object is always the same node.
4. **Questions:** an LLM gets a short description of the graph and turns your question into a SPARQL query; only
   read-only queries run.

**Limits:** the graph is only as good as the extraction; names the graph does not have (typos, "M1") find nothing.
""")
    else:
        q1 = pd.read_csv(ROOT / "results" / "q1_extraction.csv")
        q2 = pd.read_csv(ROOT / "results" / "q2_questions.csv")
        n_sources = sum(1 for _ in g.subjects(None, AK.Source))
        best = q1[q1.method != "text search (baseline)"].sort_values("f1", ascending=False).iloc[0]
        base = q1[q1.method == "text search (baseline)"].iloc[0]

        st.subheader("1. Papers")
        st.markdown(f"""
{n_papers:,} papers from the INSPIRE-HEP API, 105 for each of 10 experiments (IceCube, KM3NeT, ANTARES, H.E.S.S.,
MAGIC, VERITAS, HAWC, LHAASO, Pierre Auger, Fermi-LAT), 2016 or later. INSPIRE's curators label each paper with its
experiment: these labels are the correct answers for measuring the LLMs. 250 papers are kept apart as a test set.
""")
        st.subheader("2. Extraction, and which LLM is best (Q1)")
        st.markdown(f"""
One LLM call per paper: instructions, title and abstract, and the required answer format (a JSON schema). The
answer is checked (Pydantic); an invalid one is sent back with the error, at most twice. Experiment names are mapped
onto a controlled vocabulary ("Fermi Large Area Telescope" → Fermi-LAT). Eight LLMs were scored on the 250 test papers
against INSPIRE's labels, and compared with a plain text search for the experiment names. The best,
**{short(best.method)}** (F1 {best.f1:.3f}), built the graph; the text search reaches {base.f1:.3f}: it finds almost
every name but cannot tell a paper's own data from a mention.
""")
        st.dataframe(q1[["method", "precision", "recall", "f1"]]
                     .assign(method=q1.method.map(short)).sort_values("f1", ascending=False), hide_index=True)

        st.subheader("3. Knowledge graph")
        st.markdown(f"""
An RDF graph of {len(g):,} triples (subject – link – object), e.g. *paper – uses data from – MAGIC*,
*paper – studies – Crab Nebula*, *MAGIC – detects – gamma rays*. Papers keep their INSPIRE address as ID, so anyone
can look them up. Experiments form a controlled vocabulary (SKOS); the {n_sources} sky objects are unified with the
SIMBAD catalogue ("Crab", "Crab Nebula" → one node). Saved as one Turtle file; no database server.
""")
        st.subheader("4. Questions → SPARQL, and which LLM writes the best queries (Q2)")
        st.markdown(f"""
The LLM gets a short description of the graph (its links, the 10 experiments, how to find a sky object by name),
three example questions with their queries, and your question. Its query is checked before it runs: valid SPARQL,
read-only, at most 60 s; on an error it is sent back, at most twice. Eight LLMs answered
{int(q2.questions.iloc[0])} test questions written in advance (easy / medium / hard). Both the LLM's query and a
hand-written correct query are run, and their answers compared (execution accuracy).
""")
        st.dataframe(q2[["model", "correct", "easy", "medium", "hard"]]
                     .assign(model=q2.model.map(short)), hide_index=True)

        st.subheader("Limits")
        st.markdown("""
- The graph is only as good as the extraction (Q1), and abstracts only, no full text.
- INSPIRE labels a paper's main experiment only, so the measured precision is too low rather than too high.
- The 30 test questions are self-written and too easy to rank the strong models.
- Names the graph does not have (typos, other names such as "M1") find nothing; the page suggests close spellings.
""")


def paper_page():
    st.header("Paper inspector")
    st.write("One paper through the pipeline: its abstract, what the LLM (Qwen3.6-35B) extracted from it, how "
             "INSPIRE labels it, and its links in the graph.")
    papers, answers = raw_files()
    all_papers = sorted(g.subjects(None, AK.Paper), key=lambda p: str(g.value(p, DCTERMS.title)))
    titles = {p: f"{g.value(p, DCTERMS.title)} ({g.value(p, DCTERMS.date)})" for p in all_papers}
    start = next((p for p in all_papers if p.endswith("/2635561")), all_papers[0])   # MAGIC, Crab Nebula
    paper = st.selectbox("Paper (type to search the titles)", all_papers, index=all_papers.index(start),
                         format_func=titles.get)
    pid = int(paper.split("/")[-1])

    st.markdown(f"**{latex_text(str(g.value(paper, DCTERMS.title)))}** ({g.value(paper, DCTERMS.date)}) · "
                f"[INSPIRE]({paper})")
    with st.expander("Abstract", expanded=True):
        if pid in papers:
            st.markdown(latex_text(papers[pid]["abstract"]))
            st.caption(f"Source: {papers[pid]['abstract_source']}, via INSPIRE-HEP (CC0).")
        else:
            st.caption(f"Not shown: this abstract does not come from arXiv or CERN, and INSPIRE's terms allow "
                       f"republishing only those. [Read it on INSPIRE]({paper}).")

    st.subheader("Experiments: LLM vs INSPIRE")
    st.caption("What the LLM read from the abstract (does the paper analyse an experiment's data, or only name it?) "
               "next to INSPIRE's label, which the benchmark treats as the correct answer. Only our 10 experiments "
               "are shown; others the LLM named (e.g. Swift) are not in the graph.")
    uses, mentions = set(g.objects(paper, AK.usesDataFrom)), set(g.objects(paper, AK.mentions))
    inspire = set(g.objects(paper, AK.inspireLabel))
    rows = [{"experiment": label(g, e), "LLM: uses its data": "✓" if e in uses else "",
             "LLM: only mentions": "✓" if e in mentions else "", "INSPIRE label": "✓" if e in inspire else ""}
            for e in sorted(uses | mentions | inspire, key=lambda e: label(g, e))]
    if rows:
        st.dataframe(pd.DataFrame(rows), hide_index=True)
    if pid in answers and not answers[pid]["ok"]:
        st.warning("The LLM call failed for this paper (time-out): the graph has only its title, year and label.")
    elif uses == inspire:
        st.success("The LLM agrees with INSPIRE on the experiments whose data the paper uses.")
    else:
        st.info("The LLM and INSPIRE differ here. INSPIRE labels a paper's main experiment only, so an extra "
                "experiment from the LLM is not always wrong: the benchmark then counts a correct answer as a "
                "mistake. Read the abstract to judge.")

    st.subheader("Sky objects")
    st.caption("The objects the LLM says the paper studies. Single objects (e.g. OP 313) are looked up in SIMBAD, "
               "the astronomers' catalogue, so every name of an object leads to one node in the graph.")
    sources = sorted(g.objects(paper, AK.studies), key=lambda s: label(g, s))
    if sources:
        st.dataframe(pd.DataFrame([{"in the graph as": label(g, s),
                                    "SIMBAD": str(g.value(s, RDFS.seeAlso) or "")} for s in sources]),
                     hide_index=True,
                     column_config={"SIMBAD": st.column_config.LinkColumn(display_text="click to open")})
        st.caption("No SIMBAD link: a class of objects (e.g. \"blazar\", \"FSRQ\") or a name SIMBAD does not "
                   "know. It still gets a node, named as the LLM wrote it (case ignored), so the graph holds "
                   "\"blazar\" and \"blazars\" as two nodes. With a SIMBAD link, the node is named by SIMBAD's main "
                   "ID (OP 313 → US 371), so all names of the object meet in one node.")
    else:
        st.write("None.")

    if pid in answers and answers[pid]["ok"]:
        with st.expander("The LLM's raw answer (JSON), before the names were mapped onto the vocabulary"):
            st.json(answers[pid]["output"])

    nodes = uses | mentions | set(sources)
    if nodes:
        st.subheader("This paper in the graph")
        links = [AK.usesDataFrom, AK.studies, AK.mentions]
        show_picture(answer_picture(g, [paper], nodes, links), height=420)


def stack_page():
    st.header("Tech stack")
    st.write("What each part of the project is built with.")

    cfg = yaml.safe_load((ROOT / "endpoints.yaml").read_text())
    models = ", ".join(short(m) for m in cfg["models"])
    rows = [
        ("Language", "Python", "all steps"),
        ("Data", "INSPIRE-HEP REST API", "1,050 papers with curated experiment labels (step 1)"),
        ("Data", "httpx", "HTTP requests to INSPIRE and SIMBAD"),
        ("LLM extraction", "pydantic-ai", "LLM calls, JSON mode, retries (steps 2, 4)"),
        ("LLM extraction", "Pydantic", "the answer format (JSON schema) and its validation"),
        ("LLMs", "OpenAI-compatible APIs", "NHR@FAU and Uni Passau endpoints (university infrastructure), OpenRouter (paid)"),
        ("LLMs", "8 models", models),
        ("Knowledge graph", "RDF, Turtle", "W3C standard for linked data; the graph is one Turtle file (step 3)"),
        ("Knowledge graph", "SKOS", "controlled vocabulary of experiments and messengers"),
        ("Knowledge graph", "rdflib", "holds the graph in memory, answers SPARQL; no database server"),
        ("Knowledge graph", "SIMBAD (CDS Strasbourg)", "astronomers' catalogue: one ID per sky object"),
        ("Questions", "SPARQL", "query language for RDF, written by the LLM (step 4)"),
        ("Evaluation", "own Python code", "precision, recall, F1; execution accuracy; bootstrap intervals"),
        ("Evaluation", "pandas", "tables on this page"),
        ("Pictures", "pyvis (vis.js)", "interactive network pictures"),
        ("Pictures", "matplotlib", "figures in the report"),
        ("App", "Streamlit", "this web page"),
        ("Report", "LaTeX (acmart)", "results report; every number generated by a script"),
        ("Project", "git, YAML", "versioned code, prompts, test questions and model list"),
    ]
    st.dataframe(pd.DataFrame(rows, columns=["Part", "Tool", "Used for"]), hide_index=True,
                 width="stretch")


# ---------- left side: what it is, pages, the graph in numbers, developer ----------
pages = [st.Page(ask_page, title="Ask", icon=":material/chat:", default=True),
         st.Page(explore_page, title="Explore the graph", icon=":material/hub:"),
         st.Page(paper_page, title="Paper inspector", icon=":material/article:"),
         st.Page(about_page, title="How it works", icon=":material/info:"),
         st.Page(stack_page, title="Tech stack", icon=":material/build:")]
current = st.navigation(pages, position="hidden")                   # links drawn below, under the description
with st.sidebar:
    st.markdown("## ✦ AstroKG")
    st.image(ROOT / "assets" / "crab_nebula.jpg", width="stretch",
             caption="Crab Nebula. Image: NASA, ESA, J. Hester and A. Loll (Arizona State University), public domain")
    st.caption(f"A knowledge graph of {n_papers:,} astroparticle physics papers (INSPIRE-HEP), built by LLMs from "
               "their abstracts: which experiments' data each paper uses and which sky objects it studies. "
               "Ask it in plain English, or explore it as a network.")
    for pg in pages:
        st.page_link(pg)
    st.divider()
    c1, c2 = st.columns(2)
    c1.metric("Papers", f"{n_papers:,}")
    c2.metric("Experiments", sum(1 for _ in g.subjects(None, AK.experiments)))
    c1.metric("Sky objects", sum(1 for _ in g.subjects(None, AK.Source)))
    c2.metric("Facts (triples)", f"{len(g):,}")
    st.download_button("Download the graph (Turtle)", (ROOT / "graph" / "astrokg.ttl").read_bytes(), "astrokg.ttl",
                       "text/turtle", icon=":material/download:", width="stretch",
                       help="The whole knowledge graph as open RDF data; loads into any RDF tool.")
    st.divider()
    st.caption(f"Developed by **{DEVELOPER}**")
current.run()
