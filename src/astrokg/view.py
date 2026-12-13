"""Interactive pictures of parts of the graph (pyvis), used by scripts/visualize.py and the demo app (app.py).

Two pictures: the neighbourhood of one source or experiment (its papers and what they link to), and the papers
behind an answer (the papers the answer lists or counts, or else the papers that link what the question names to
what the answer returns).
"""

import html
import re

from pyvis.network import Network
from rdflib import RDF, SKOS, Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS

AK = Namespace("https://example.org/astrokg/")
MAX_PAPERS = 150                                                     # more is unreadable as a picture

# Okabe–Ito colours (colour-blind safe); shape differs too, so colour is never the only cue
STYLE = {"source": ("#E69F00", "star"), "paper": ("#9E9E9E", "dot"), "experiment": ("#0072B2", "box")}
LINKS = {AK.usesDataFrom: "uses data from", AK.studies: "studies", AK.mentions: "mentions"}


def kind(g: Graph, node) -> str | None:
    if (node, RDF.type, AK.Source) in g:
        return "source"
    if (node, SKOS.inScheme, AK.experiments) in g:
        return "experiment"
    return None


def label(g: Graph, node) -> str:
    return str(g.value(node, SKOS.prefLabel) or node.split("/")[-1])


def find(g: Graph, name: str):
    """The source or experiment with this name (official or other spelling, case ignored), or None."""
    name = name.strip().lower()
    for pred in (SKOS.prefLabel, SKOS.altLabel):
        for node, _, lab in g.triples((None, pred, None)):
            if str(lab).lower() == name and kind(g, node):
                return node
    return None


def legend_html() -> str:
    return " &nbsp; ".join(f'<span style="color:{c}">{"★" if s == "star" else "■" if s == "box" else "●"}</span> {k}'
                           for k, (c, s) in STYLE.items())


def _network(g: Graph, papers, nodes, links) -> Network:
    """papers and nodes (sources/experiments) as a network; an edge for each link of a paper to one of the nodes."""
    net = Network(height="600px", width="100%", directed=True, cdn_resources="in_line")
    for node in nodes:
        colour, shape = STYLE[kind(g, node)]
        # large font: vis.js hides labels that get too small when the whole network is fitted into view
        net.add_node(str(node), label=html.escape(label(g, node)), color=colour, shape=shape, size=40,
                     font={"size": 44, "color": "white" if shape == "box" else "black"})
    for paper in papers:
        pid = paper.split("/")[-1]
        colour, shape = STYLE["paper"]
        net.add_node(str(paper), label=pid, color=colour, shape=shape, size=10,
                     title=html.escape(f"{g.value(paper, DCTERMS.title)} ({g.value(paper, DCTERMS.date)})\n"
                                             f"inspirehep.net/literature/{pid}"))   # text, never HTML
        for pred in links:
            for other in g.objects(paper, pred):
                if other in nodes:
                    net.add_edge(str(paper), str(other), title=LINKS[pred], color="#BDBDBD",
                                 dashes=pred == AK.mentions)
    net.barnes_hut(gravity=-4000, spring_length=120)
    return net


def neighbourhood(g: Graph, centre) -> tuple[str, list]:
    """A source: its papers and the experiments whose data they use. An experiment: its papers and the sources they
    study. Returns (html, papers)."""
    is_source = kind(g, centre) == "source"
    to_centre, outward = (AK.studies, AK.usesDataFrom) if is_source else (AK.usesDataFrom, AK.studies)
    papers = sorted(set(g.subjects(to_centre, centre)))
    nodes = {centre} | {o for p in papers for o in g.objects(p, outward)}
    return _network(g, papers, nodes, [to_centre, outward]).generate_html(), papers


def nodes_in_query(query: str, g: Graph) -> set:
    """Sources and experiments the query names: by address (exp:MAGIC, src:M_1) or by a name in quotes."""
    found = set()
    for prefix, local in re.findall(r"\b(exp|src):([A-Za-z0-9_.+%-]*[A-Za-z0-9_+%-])", query):
        found.add(URIRef(dict(g.namespaces())[prefix] + local))
    found |= {find(g, s) for s in re.findall(r'"([^"]+)"', query)}
    return {n for n in found if n is not None and kind(g, n)}


def nodes_in_answer(rows, g: Graph) -> set:
    """Sources and experiments in the answer: as addresses or as names."""
    found = set()
    for row in rows:
        for v in row:
            if isinstance(v, URIRef) and kind(g, v):
                found.add(v)
            elif isinstance(v, Literal) and (node := find(g, str(v))):
                found.add(node)
    return found


def counted_papers(query: str, g: Graph) -> set:
    """The papers a counting query counts: its COUNT(?p) turned into SELECT DISTINCT ?p over the same WHERE block
    (grouping, order and limit dropped). Empty if it counts something else or the new query fails."""
    from astrokg.sparql import run_query                             # here: sparql imports pydantic-ai, view should not
    count = re.search(r"COUNT\s*\(\s*(?:DISTINCT\s+)?\?(\w+)\s*\)", query, re.I)
    select, where = re.search(r"\bSELECT\b", query, re.I), re.search(r"\bWHERE\b", query, re.I)
    if not (count and select and where) or where.start() < select.start():
        return set()
    listing = query[:select.start()] + f"SELECT DISTINCT ?{count.group(1)} " + query[where.start():query.rindex("}") + 1]
    try:
        _, rows = run_query(listing, g)
    except Exception:
        return set()
    return {r[0] for r in rows if isinstance(r[0], URIRef) and (r[0], RDF.type, AK.Paper) in g}


def papers_behind(query: str, rows, g: Graph) -> tuple[list, set, list]:
    """The papers behind an answer: the papers the answer lists, if it lists any (exact); for a count of papers, the
    counted papers (exact); else papers linked to something the question names and, if the answer has sources or
    experiments, to one of those (a heuristic). Returns (papers, nodes, links)."""
    asked, answered = nodes_in_query(query, g), nodes_in_answer(rows, g)
    links = [AK.usesDataFrom, AK.studies] + ([AK.mentions] if "ak:mentions" in query else [])
    listed = {v for row in rows for v in row if isinstance(v, URIRef) and (v, RDF.type, AK.Paper) in g}
    if not listed and not answered:                  # e.g. "how many papers use IceCube data, although INSPIRE ...?"
        listed = counted_papers(query, g)
    if listed:                                       # e.g. "which papers use neutrino data?": a messenger, no node
        nodes = asked | answered or {e for p in listed for e in g.objects(p, AK.usesDataFrom)}
        return sorted(listed), nodes, links
    linked = lambda nodes: {p for n in nodes for pred in links for p in g.subjects(pred, n)}
    if asked and answered:
        papers = linked(asked) & linked(answered)
    else:
        papers = linked(asked or answered)
    return sorted(papers), asked | answered, links


def answer_picture(g: Graph, papers, nodes, links) -> str:
    return _network(g, papers, nodes, links).generate_html()
