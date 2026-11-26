"""Run a SPARQL query on the graph (graph/astrokg.ttl) and print the result as a table. Free, offline.

The prefixes ak:, exp:, src:, msg:, paper:, skos:, dcterms: are known, so queries need no PREFIX lines.

    .venv/bin/python scripts/query.py                       # example: which experiments have papers on the Crab Nebula?
    .venv/bin/python scripts/query.py "SELECT ?p WHERE { ?p ak:usesDataFrom exp:IceCube } LIMIT 5"
    .venv/bin/python scripts/query.py my_query.rq           # a query saved in a file
"""

import sys
from pathlib import Path

from rdflib import Graph, URIRef

GRAPH = Path(__file__).resolve().parents[1] / "graph" / "astrokg.ttl"

EXAMPLE = """
SELECT ?exp (COUNT(?paper) AS ?n) WHERE {
  ?paper ak:studies src:M_1 ;          # src:M_1 = the Crab Nebula (SIMBAD's M 1)
         ak:usesDataFrom ?exp .
} GROUP BY ?exp ORDER BY DESC(?n)
"""


def main():
    arg = sys.argv[1] if len(sys.argv) > 1 else EXAMPLE
    query = Path(arg).read_text() if arg.endswith(".rq") else arg
    g = Graph().parse(GRAPH)                                  # the file's prefixes become known to queries
    result = g.query(query)

    def short(value) -> str:                                  # exp:MAGIC instead of the full URI; plain text and numbers
        if value is None:
            return ""
        return value.n3(g.namespace_manager) if isinstance(value, URIRef) else str(value)

    rows = [[short(v) for v in row] for row in result]
    header = [str(v) for v in result.vars]
    widths = [max(len(x) for x in col) for col in zip(header, *rows)]
    print("  ".join(h.ljust(w) for h, w in zip(header, widths)))
    print("  ".join("-" * w for w in widths))
    for row in rows:
        print("  ".join(x.ljust(w) for x, w in zip(row, widths)))
    print(f"({len(rows)} rows)")


if __name__ == "__main__":
    main()
