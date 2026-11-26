"""Interactive picture of one part of the graph: a source or an experiment, its papers, and what those papers link to.

A source in the middle (e.g. the Crab Nebula) shows its papers and the experiments whose data they use; an experiment
in the middle shows its papers and the sources they study. The whole graph (~1,800 nodes) would be unreadable.
Opens in any browser, works offline; drag, zoom, hover a paper for its title. Free, no LLM.

    .venv/bin/python scripts/visualize.py                    # the Crab Nebula
    .venv/bin/python scripts/visualize.py "Mrk 421"          # any name the LLM used for a source
    .venv/bin/python scripts/visualize.py KM3NeT             # or an experiment
"""

import re
import sys
from pathlib import Path

from pyvis.network import Network
from rdflib import RDF, SKOS, Graph, Namespace
from rdflib.namespace import DCTERMS

ROOT = Path(__file__).resolve().parents[1]
GRAPH = ROOT / "graph" / "astrokg.ttl"
OUT = ROOT / "graph" / "views"
AK = Namespace("https://example.org/astrokg/")

# Okabe–Ito colours (colour-blind safe); shape differs too, so colour is never the only cue
STYLE = {"source": ("#E69F00", "star"), "paper": ("#9E9E9E", "dot"), "experiment": ("#0072B2", "box")}


def find(g: Graph, name: str):
    """The source or experiment with this name (official or other spelling, case ignored)."""
    for node, _, label in g.triples((None, None, None)):
        if _ in (SKOS.prefLabel, SKOS.altLabel) and str(label).lower() == name.lower():
            return node
    sys.exit(f"'{name}' is not a source or experiment name in the graph")


def label(g: Graph, node) -> str:
    return str(g.value(node, SKOS.prefLabel) or node.split("/")[-1])


def main():
    name = sys.argv[1] if len(sys.argv) > 1 else "Crab Nebula"
    g = Graph().parse(GRAPH)
    centre = find(g, name)
    is_source = (centre, RDF.type, AK.Source) in g
    # source in the middle: papers that study it → their experiments; experiment: papers using it → their sources
    to_centre, outward = (AK.studies, AK.usesDataFrom) if is_source else (AK.usesDataFrom, AK.studies)
    centre_kind, outer_kind = ("source", "experiment") if is_source else ("experiment", "source")

    heading = f"papers on {label(g, centre)}" if is_source else f"papers using {label(g, centre)}"
    net = Network(height="88vh", width="100%", directed=True, cdn_resources="in_line")
    colour, shape = STYLE[centre_kind]
    net.add_node(str(centre), label=label(g, centre), color=colour, shape=shape, size=40,
                 font={"size": 22, "color": "white" if shape == "box" else "black"})

    papers = sorted(set(g.subjects(to_centre, centre)))
    for paper in papers:
        pid = paper.split("/")[-1]
        title, year = g.value(paper, DCTERMS.title), g.value(paper, DCTERMS.date)
        colour, shape = STYLE["paper"]
        net.add_node(str(paper), label=pid, color=colour, shape=shape, size=10,
                     title=f"{title} ({year})\ninspirehep.net/literature/{pid}")
        net.add_edge(str(paper), str(centre), title=to_centre.split("/")[-1], color="#BDBDBD")
        for other in g.objects(paper, outward):
            colour, shape = STYLE[outer_kind]
            net.add_node(str(other), label=label(g, other), color=colour, shape=shape, size=22,
                         font={"color": "white" if shape == "box" else "black"})
            net.add_edge(str(paper), str(other), title=outward.split("/")[-1], color="#BDBDBD")

    net.barnes_hut(gravity=-4000, spring_length=120)
    OUT.mkdir(exist_ok=True)
    out = OUT / f"{re.sub(r'[^A-Za-z0-9]+', '_', label(g, centre)).strip('_').lower()}.html"
    net.write_html(str(out))

    # a small legend and how-to line above the picture (pyvis has no legend of its own)
    legend = " &nbsp; ".join(f'<span style="color:{c}">{"★" if s == "star" else "■" if s == "box" else "●"}</span> {k}'
                             for k, (c, s) in STYLE.items())
    note = (f'<div style="font-family:sans-serif;margin:8px 12px"><b>AstroKG: {heading}</b> &nbsp;·&nbsp; {legend}'
            f' &nbsp;·&nbsp; {len(papers)} papers'
            f' &nbsp;·&nbsp; drag, zoom, hover a paper for its title</div>')
    html = out.read_text().replace("<body>", "<body>\n" + note, 1)
    out.write_text(html)
    print(f"{len(papers)} papers → {out.relative_to(ROOT)}  (open it in a browser)")


if __name__ == "__main__":
    main()
