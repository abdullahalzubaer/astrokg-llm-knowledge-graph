"""Step 4: a question in plain English -> SPARQL query (by an LLM) -> answer from the graph (docs/step4_questions.md).

Used by scripts/04_ask.py (one question) and the benchmark 4b (all questions).
"""

import asyncio
import difflib
import itertools
import multiprocessing
import re
import time

from pydantic_ai import Agent, ModelRetry, RunContext, capture_run_messages
from pydantic_ai.exceptions import UnexpectedModelBehavior
from pydantic_ai.messages import ModelResponse, TextPart
from rdflib import SKOS, Graph, Literal, URIRef
from rdflib.plugins.sparql import prepareQuery
from rdflib.plugins.sparql.parserutils import CompValue

from astrokg.llm import ROOT, build_model

GRAPH = ROOT / "graph" / "astrokg.ttl"
MAX_RETRIES = 2                                                      # D4: two more tries after an invalid query, as in step 2
QUERY_TIMEOUT_S = 60                                                 # a query running longer counts as an error
MAX_ROWS = 5000                                                      # a larger answer counts as an error (memory)


def load_graph() -> Graph:
    return Graph().parse(GRAPH)                                      # the file's prefixes (ak:, exp:, ...) become known


def extract_query(text: str) -> str:
    """The query from the LLM's answer: the ```sparql block if there is one, else the whole text."""
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S)
    m = re.search(r"```(?:sparql)?[ \t]*\n(.*?)```", text, flags=re.S | re.I)
    return (m.group(1) if m else text).strip()


def _parts(node):
    """Every part of a parsed query (rdflib's CompValue tree)."""
    yield node
    children = node.values() if isinstance(node, dict) else node if isinstance(node, (list, tuple)) else ()
    for child in children:
        if isinstance(child, (dict, list, tuple)):
            yield from _parts(child)


def check(query: str, g: Graph):
    """Parse the query; refuse anything that is not a SELECT (D3), and anything that would make the server fetch
    other data from the web: SERVICE <url> (rdflib really sends the request) and FROM <url>. Raises if invalid."""
    prepared = prepareQuery(query, initNs=dict(g.namespaces()))
    if prepared.algebra.name != "SelectQuery":
        raise ValueError(f"only SELECT queries are allowed, this is a {prepared.algebra.name}")
    if prepared.algebra.get("datasetClause"):
        raise ValueError("FROM is not allowed: query the graph itself")
    if any(isinstance(n, CompValue) and n.name == "ServiceGraphPattern" for n in _parts(prepared.algebra)):
        raise ValueError("SERVICE is not allowed: query the graph itself")
    return prepared


def run_query(query: str, g: Graph) -> tuple[list[str], list[tuple]]:
    """Check and run a query; returns (column names, rows). It runs in a copy of this process (fork), which is
    stopped after QUERY_TIMEOUT_S seconds: a badly written query can run for hours, and a thread cannot be stopped."""
    prepared = check(query, g)
    ctx = multiprocessing.get_context("fork")
    receive, send = ctx.Pipe(duplex=False)

    def child():
        try:
            result = g.query(prepared)
            rows = [tuple(r) for r in itertools.islice(result, MAX_ROWS + 1)]
            if len(rows) > MAX_ROWS:
                raise ValueError(f"the answer has more than {MAX_ROWS} rows; count or group the results instead")
            send.send((True, ([str(v) for v in result.vars], rows)))
        except Exception as exc:
            send.send((False, f"{type(exc).__name__}: {exc}"))

    proc = ctx.Process(target=child)
    proc.start()
    send.close()
    try:
        if not receive.poll(QUERY_TIMEOUT_S):
            raise TimeoutError(f"the query ran longer than {QUERY_TIMEOUT_S} s")
        ok, payload = receive.recv()
    finally:
        proc.kill()
        proc.join()
    if not ok:
        raise RuntimeError(payload)
    return payload


def build_agent(model: str, g: Graph, prompt: str = "sparql_v1") -> Agent:
    """The LLM with the prompt (D1). Its answer is checked and run; on an error the message goes back (D4)."""
    llm, settings = build_model(model)
    agent = Agent(llm, deps_type=dict, instructions=(ROOT / "prompts" / f"{prompt}.md").read_text(),
                  model_settings=settings, retries=MAX_RETRIES)

    @agent.output_validator
    async def validate(ctx: RunContext[dict], text: str) -> str:
        query = extract_query(text)
        try:
            ctx.deps["answer"] = await asyncio.to_thread(run_query, query, g)   # kept: not run twice
        except Exception as exc:
            raise ModelRetry(f"This query failed: {type(exc).__name__}: {str(exc)[:500]}\nWrite a corrected query.")
        return query

    return agent


async def ask(agent: Agent, question: str) -> dict:
    """One question -> {ok, query, vars, rows, requests, retries, seconds, tokens}. ok=False with the error if no
    valid query came back; invalid=True if that was because the LLM's queries failed (not e.g. a network error)."""
    row = {"question": question}
    deps = {}
    start = time.monotonic()
    with capture_run_messages() as messages:
        try:
            result = await agent.run(question, deps=deps)
            row.update(ok=True, query=result.output, vars=deps["answer"][0], rows=deps["answer"][1])
        except Exception as exc:                                     # invalid every time, HTTP error, timeout
            row.update(ok=False, invalid=isinstance(exc, UnexpectedModelBehavior), vars=[], rows=[],
                       error=f"{type(exc).__name__}: {str(exc)[:300]}")
    responses = [m for m in messages if isinstance(m, ModelResponse)]
    if not row["ok"]:
        row["query"] = extract_query("".join(p.content for p in responses[-1].parts if isinstance(p, TextPart))
                                     if responses else "")
    row["requests"] = len(responses)
    row["retries"] = max(len(responses) - 1, 0)
    row["input_tokens"] = sum(m.usage.input_tokens for m in responses)
    row["output_tokens"] = sum(m.usage.output_tokens for m in responses)
    row["seconds"] = round(time.monotonic() - start, 2)
    return row


class Scorer:
    """Execution accuracy (D8): an answer is a set of rows; row order, column order and column names are ignored.
    An experiment counts the same as its address or any of its names, a source as its address or any of its names
    (both become the set of the source's names), a number as a number (114 = "114"). The same value twice in a row
    counts once (an experiment as address and name); a different extra column makes the answer wrong (W2)."""

    def __init__(self, g: Graph):
        self.g = g
        self.names = {}                                              # any name -> what it stands for
        for s in set(g.subjects(SKOS.prefLabel, None)):
            labels = {str(x) for p in (SKOS.prefLabel, SKOS.altLabel) for x in g.objects(s, p)}
            meaning = frozenset(labels) if "/source/" in s else str(g.value(s, SKOS.prefLabel))
            self.names.update(dict.fromkeys(labels, meaning))

    def cell(self, v):
        if v is None:
            return ""
        if isinstance(v, URIRef):
            if "/source/" in v:
                return frozenset(str(x) for p in (SKOS.prefLabel, SKOS.altLabel) for x in self.g.objects(v, p))
            return str(self.g.value(v, SKOS.prefLabel) or v)
        if isinstance(v, Literal):
            py = v.toPython()
            if isinstance(py, (int, float)) and not isinstance(py, bool) or type(py).__name__ == "Decimal":
                if float(py).is_integer():
                    return str(int(py))
        return self.names.get(str(v), str(v))

    def answer(self, rows) -> set:
        key = lambda c: (isinstance(c, frozenset), sorted(c) if isinstance(c, frozenset) else c)
        return {tuple(sorted({self.cell(v) for v in row}, key=key)) for row in rows}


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
