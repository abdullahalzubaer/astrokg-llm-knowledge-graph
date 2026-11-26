"""Step 3: build the RDF knowledge graph from Qwen3.6's answers for all papers (docs/step3_graph.md).

Experiments and messengers come from the vocabulary (SKOS); per paper: title, year, INSPIRE's label, and the LLM's
facts (usesDataFrom, mentions, studies). Source names are looked up in SIMBAD (cached in graph/simbad_cache.json,
so a rerun gives the same graph and makes no new requests). No LLM calls, free.

    .venv/bin/python scripts/03_build_graph.py
"""

import json
import re
import time
import urllib.parse
from collections import Counter, defaultdict

import httpx
from rdflib import RDF, RDFS, SKOS, XSD, Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS

from astrokg.llm import ROOT
from astrokg.vocab import canonical_from_alias, load_experiments

MODEL = "Qwen/Qwen3.6-35B-A3B-FP8"                                       # D2
RUN = ROOT / "runs" / "extract" / "extract_v1" / f"{MODEL.replace('/', '__')}.jsonl"
PAPERS = ROOT / "data" / "papers.jsonl"
OUT = ROOT / "graph"
CACHE = OUT / "simbad_cache.json"
SESAME = "https://cds.unistra.fr/cgi-bin/nph-sesame/-oI/S?"              # SIMBAD name resolver (CDS), public

AK = Namespace("https://example.org/astrokg/")                           # placeholder namespace (W4)
EXP, SRC, MSG = (Namespace(f"{AK}{x}/") for x in ("experiment", "source", "messenger"))
PAPER = Namespace("https://inspirehep.net/literature/")                  # D3


def slug(text: str) -> str:
    """A URI-safe name: 'M   1' -> 'M_1', 'gamma ray' -> 'gamma_ray'."""
    return re.sub(r"[^A-Za-z0-9.+-]+", "_", text.strip()).strip("_")


def source_id(name: str) -> str:
    """Source URI part, lossless: spaces -> '_', other unusual characters percent-encoded ('M   1' -> 'M_1',
    'γ-ray sources' -> '%CE%B3-ray_sources'), so two different names never get the same URI."""
    return urllib.parse.quote(re.sub(r"\s+", "_", name.strip()), safe="._+-")


def exp_uri(name: str):
    """Experiment URI without dots: 'H.E.S.S.' -> exp:HESS. In SPARQL a final dot ends the line, so exp:H.E.S.S.
    would silently match nothing; experiment URIs are written by hand and by LLMs in step 4."""
    return EXP[slug(name.replace(".", ""))]


def last_rows(path) -> dict:
    """Last line per paper (a rerun after a timeout replaces the earlier line)."""
    rows = {}
    for line in path.read_text().splitlines():
        r = json.loads(line)
        rows[r["inspire_id"]] = r
    return rows


def simbad_lookup(names: set) -> dict:
    """{name: {"oid", "main_id", "otype"} or None}; only names not yet in the cache are sent to SIMBAD (D7)."""
    cache = json.loads(CACHE.read_text()) if CACHE.exists() else {}
    todo = sorted(n for n in names if n not in cache)
    if todo:
        print(f"SIMBAD: {len(todo)} new names to look up ({len(cache)} cached)")
    with httpx.Client(timeout=30, follow_redirects=True) as client:
        for i, name in enumerate(todo, 1):
            text = client.get(SESAME + urllib.parse.quote(name)).text
            hit = dict(re.findall(r"^%(@|I\.0|C\.0) (.+)$", text, re.M))
            cache[name] = ({"oid": hit["@"].lstrip("@"), "main_id": hit["I.0"].strip(), "otype": hit.get("C.0")}
                           if "@" in hit and "I.0" in hit else None)
            if i % 50 == 0 or i == len(todo):
                CACHE.write_text(json.dumps(cache, indent=1, sort_keys=True))
                print(f"  {i}/{len(todo)}")
            time.sleep(0.2)                                                  # be polite to a public service
    return cache


def main():
    experiments = load_experiments()
    papers = [json.loads(line) for line in PAPERS.read_text().splitlines()]
    rows = last_rows(RUN)
    OUT.mkdir(exist_ok=True)

    g = Graph()
    for prefix, ns in [("ak", AK), ("exp", EXP), ("src", SRC), ("msg", MSG), ("paper", PAPER),
                       ("skos", SKOS), ("dcterms", DCTERMS)]:
        g.bind(prefix, ns)

    # Vocabulary as SKOS (D4): one concept per experiment and messenger; ak:detects is hand-made
    g.add((AK.experiments, RDF.type, SKOS.ConceptScheme))
    g.add((AK.messengers, RDF.type, SKOS.ConceptScheme))
    for name, info in experiments.items():
        e = exp_uri(name)
        g.add((e, RDF.type, SKOS.Concept))
        g.add((e, SKOS.inScheme, AK.experiments))
        g.add((e, SKOS.prefLabel, Literal(name)))
        for alias in info["aliases"]:
            if alias != name:
                g.add((e, SKOS.altLabel, Literal(alias)))
        for m in info["messengers"]:
            g.add((MSG[slug(m)], RDF.type, SKOS.Concept))
            g.add((MSG[slug(m)], SKOS.inScheme, AK.messengers))
            g.add((MSG[slug(m)], SKOS.prefLabel, Literal(m)))
            g.add((e, AK.detects, MSG[slug(m)]))

    # Sources: one SIMBAD lookup per distinct name (D7)
    ok = {i: r for i, r in rows.items() if r["ok"]}
    simbad = simbad_lookup({s.strip() for r in ok.values() for s in r["output"]["sources"] if s.strip()})
    spellings = defaultdict(Counter)                                     # source URI -> spellings the LLM used
    resolved = {}                                                        # source URI -> SIMBAD hit

    def source_uri(name: str) -> URIRef:
        hit = simbad.get(name)
        if hit:
            uri = SRC[source_id(hit["main_id"])]
            resolved[uri] = hit
        else:
            uri = SRC[source_id(name.lower())]                           # not in SIMBAD: as written, case ignored (W1)
        spellings[uri][name] += 1
        return uri

    failed, dropped = [], Counter()
    for p in papers:
        uri = PAPER[str(p["inspire_id"])]
        g.add((uri, RDF.type, AK.Paper))
        g.add((uri, DCTERMS.title, Literal(p["title"])))
        g.add((uri, DCTERMS.date, Literal(str(p["year"]), datatype=XSD.gYear)))
        for label in p["gold_experiments"]:                              # INSPIRE's label, kept apart (D6)
            g.add((uri, AK.inspireLabel, exp_uri(label)))

        r = rows.get(p["inspire_id"])
        if not r or not r["ok"]:                                         # W3
            failed.append(p["inspire_id"])
            continue
        out = r["output"]
        for field, pred in [("uses_data_from", AK.usesDataFrom), ("mentions", AK.mentions)]:
            for name in out[field]:
                canonical = canonical_from_alias(name, experiments)
                if canonical:
                    g.add((uri, pred, exp_uri(canonical)))
                else:
                    dropped[name] += 1                                   # D5: only our 10 experiments
        for name in out["sources"]:
            if name.strip():
                g.add((uri, AK.studies, source_uri(name.strip())))

    for uri, names in spellings.items():                                 # labels: most used spelling first
        g.add((uri, RDF.type, AK.Source))
        (pref, _), *others = names.most_common()
        g.add((uri, SKOS.prefLabel, Literal(pref)))
        for other, _ in others:
            g.add((uri, SKOS.altLabel, Literal(other)))
        if uri in resolved:
            ident = urllib.parse.quote(resolved[uri]["main_id"])
            g.add((uri, RDFS.seeAlso, URIRef(f"https://simbad.cds.unistra.fr/simbad/sim-id?Ident={ident}")))

    g.serialize(OUT / "astrokg.ttl", format="turtle")                    # D9

    # Counts
    n_studies = sum(1 for _ in g.triples((None, AK.studies, None)))
    n_resolved = sum(1 for _, _, s in g.triples((None, AK.studies, None)) if s in resolved)
    print(f"\ngraph/astrokg.ttl: {len(g):,} triples, {len(papers)} papers ({len(failed)} without LLM answer: {failed})")
    print(f"sources: {len(spellings)} nodes ({len(resolved)} via SIMBAD); "
          f"{n_resolved}/{n_studies} 'studies' facts point to a SIMBAD object")
    print(f"experiment names dropped (not in our 10): {sum(dropped.values())}, e.g. "
          + ", ".join(n for n, _ in dropped.most_common(8)))

    print("\npapers per experiment (usesDataFrom):")
    for row in g.query("""SELECT ?name (COUNT(?p) AS ?n) WHERE { ?p ak:usesDataFrom ?e . ?e skos:prefLabel ?name }
                          GROUP BY ?name ORDER BY DESC(?n)""", initNs={"ak": AK, "skos": SKOS}):
        print(f"  {row.name:14} {row.n}")

    print("\nmost studied sources:")
    for row in g.query("""SELECT ?s ?name (COUNT(?p) AS ?n) WHERE { ?p ak:studies ?s . ?s skos:prefLabel ?name }
                          GROUP BY ?s ?name ORDER BY DESC(?n) LIMIT 12""", initNs={"ak": AK, "skos": SKOS}):
        tag = "SIMBAD " + resolved[row.s]["main_id"] if row.s in resolved else "as written"
        print(f"  {row.n:4}  {row.name:32} ({tag})")


if __name__ == "__main__":
    main()
