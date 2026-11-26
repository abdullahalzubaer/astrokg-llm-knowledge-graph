"""Step 4: a question in plain English -> SPARQL query (by an LLM) -> answer from the graph (docs/step4_questions.md).

Used by scripts/04_ask.py (one question) and the benchmark 4b (all questions).
"""

import difflib
import re
import time

from pydantic_ai import Agent, ModelRetry, capture_run_messages
from pydantic_ai.messages import ModelResponse, TextPart
from rdflib import SKOS, Graph, URIRef
from rdflib.plugins.sparql import prepareQuery

from astrokg.llm import ROOT, build_model

GRAPH = ROOT / "graph" / "astrokg.ttl"
MAX_RETRIES = 1                                                      # D4: one more try after an invalid query


def load_graph() -> Graph:
    return Graph().parse(GRAPH)                                      # the file's prefixes (ak:, exp:, ...) become known


def extract_query(text: str) -> str:
    """The query from the LLM's answer: the ```sparql block if there is one, else the whole text."""
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S)
    m = re.search(r"```(?:sparql)?[ \t]*\n(.*?)```", text, flags=re.S | re.I)
    return (m.group(1) if m else text).strip()


def check(query: str, g: Graph):
    """Parse the query; refuse anything that is not a SELECT (D3). Raises an exception if invalid."""
    prepared = prepareQuery(query, initNs=dict(g.namespaces()))
    if prepared.algebra.name != "SelectQuery":
        raise ValueError(f"only SELECT queries are allowed, this is a {prepared.algebra.name}")
    return prepared


def build_agent(model: str, g: Graph, prompt: str = "sparql_v1") -> Agent:
    """The LLM with the prompt (D1). Its answer is checked and run; on an error the message goes back once (D4)."""
    llm, settings = build_model(model)
    agent = Agent(llm, instructions=(ROOT / "prompts" / f"{prompt}.md").read_text(), model_settings=settings,
                  retries=MAX_RETRIES)

    @agent.output_validator
    def validate(text: str) -> str:
        query = extract_query(text)
        try:
            list(g.query(check(query, g)))
        except Exception as exc:
            raise ModelRetry(f"This query failed: {type(exc).__name__}: {str(exc)[:500]}\nWrite a corrected query.")
        return query

    return agent


async def ask(agent: Agent, question: str, g: Graph) -> dict:
    """One question -> {ok, query, vars, rows, requests, retries, seconds} (or ok=False with the error)."""
    row = {"question": question}
    start = time.monotonic()
    with capture_run_messages() as messages:
        try:
            result = await agent.run(question)
            answer = g.query(check(result.output, g))
            row.update(ok=True, query=result.output, vars=[str(v) for v in answer.vars], rows=[tuple(r) for r in answer],
                       requests=result.usage.requests)
        except Exception as exc:                                     # invalid twice, HTTP error, timeout
            responses = [m for m in messages if isinstance(m, ModelResponse)]
            last = "".join(p.content for p in responses[-1].parts if isinstance(p, TextPart)) if responses else ""
            row.update(ok=False, query=extract_query(last), vars=[], rows=[], requests=len(responses),
                       error=f"{type(exc).__name__}: {str(exc)[:300]}")
    row["retries"] = max(row["requests"] - 1, 0)
    row["seconds"] = round(time.monotonic() - start, 2)
    return row


def table(vars: list[str], rows: list[tuple], g: Graph) -> str:
    """Rows as a text table; addresses shortened (exp:MAGIC), sources with their main name."""
    def short(v) -> str:
        if v is None:
            return ""
        if isinstance(v, URIRef):
            name = g.value(v, SKOS.prefLabel)
            return f"{v.n3(g.namespace_manager)}" + (f" ({name})" if name and "/source/" in v else "")
        return str(v)

    cells = [[short(v) for v in row] for row in rows]
    widths = [max(len(x) for x in col) for col in zip(vars, *cells)]
    lines = ["  ".join(h.ljust(w) for h, w in zip(vars, widths)), "  ".join("-" * w for w in widths)]
    lines += ["  ".join(x.ljust(w) for x, w in zip(row, widths)) for row in cells]
    return "\n".join(lines + [f"({len(rows)} rows)"])


def is_empty(rows: list[tuple]) -> bool:
    """No rows, or only zeros/blanks (a COUNT over nothing gives one row with 0)."""
    return all(v is None or str(v) in ("", "0") for row in rows for v in row)


def suggest_names(query: str, g: Graph, n: int = 3) -> dict[str, list[str]]:
    """For each name the query searched for that the graph does not have: the closest names it does have, by spelling
    (plain text comparison, no LLM). {"crabb nebula": ["Crab Nebula", "Crab nebula"]}"""
    labels = {}                                                      # lower case -> as written; main names first
    for pred in (SKOS.altLabel, SKOS.prefLabel):
        for _, _, label in g.triples((None, pred, None)):
            labels[str(label).lower()] = str(label)
    searched = {s.lower() for s in re.findall(r'"([^"]+)"', query) if not s.isdigit()}
    return {s: [labels[m] for m in difflib.get_close_matches(s, labels, n=n, cutoff=0.75)]
            for s in sorted(searched) if s not in labels}
