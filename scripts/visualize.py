"""Interactive picture of one part of the graph: a source or an experiment, its papers, and what those papers link to.

A source in the middle (e.g. the Crab Nebula) shows its papers and the experiments whose data they use; an experiment
in the middle shows its papers and the sources they study. The whole graph (~1,800 nodes) would be unreadable.
Opens in any browser, works offline; drag, zoom, hover a paper for its title. Free, no LLM. The demo app shows the
same picture (src/astrokg/view.py).

    .venv/bin/python scripts/visualize.py                    # the Crab Nebula
    .venv/bin/python scripts/visualize.py "Mrk 421"          # any name the LLM used for a source
    .venv/bin/python scripts/visualize.py KM3NeT             # or an experiment
"""

import re
import sys

from astrokg.sparql import ROOT, load_graph
from astrokg.view import find, kind, label, legend_html, neighbourhood

OUT = ROOT / "graph" / "views"


def main():
    name = sys.argv[1] if len(sys.argv) > 1 else "Crab Nebula"
    g = load_graph()
    centre = find(g, name)
    if centre is None:
        sys.exit(f"'{name}' is not a source or experiment name in the graph")
    html, papers = neighbourhood(g, centre)
    heading = f"papers {'on' if kind(g, centre) == 'source' else 'using'} {label(g, centre)}"
    # a small legend and how-to line above the picture (pyvis has no legend of its own)
    note = (f'<div style="font-family:sans-serif;margin:8px 12px"><b>AstroKG: {heading}</b> &nbsp;·&nbsp; '
            f'{legend_html()} &nbsp;·&nbsp; {len(papers)} papers &nbsp;·&nbsp; drag, zoom, hover a paper for its title</div>')
    OUT.mkdir(exist_ok=True)
    out = OUT / f"{re.sub(r'[^A-Za-z0-9]+', '_', label(g, centre)).strip('_').lower()}.html"
    out.write_text(html.replace("<body>", "<body>\n" + note, 1).replace('height: 600px', 'height: 88vh'))
    print(f"{len(papers)} papers → {out.relative_to(ROOT)}  (open it in a browser)")


if __name__ == "__main__":
    main()
