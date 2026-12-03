"""The query checks that keep the public demo safe (docs/step4_questions.md, D3)."""
import pytest
from rdflib import Graph, Literal, URIRef

from astrokg import sparql
from astrokg.sparql import check, run_query


@pytest.fixture
def g():
    g = Graph()
    for i in range(20):
        g.add((URIRef(f"http://example.org/p{i}"), URIRef("http://example.org/n"), Literal(i)))
    return g


def test_select_runs(g):
    vars, rows = run_query("SELECT ?s WHERE { ?s ?p ?o }", g)
    assert vars == ["s"] and len(rows) == 20


@pytest.mark.parametrize("query", [
    "SELECT * WHERE { SERVICE <http://127.0.0.1:9/x> { ?s ?p ?o } }",
    "SELECT * WHERE { ?s ?p ?o OPTIONAL { SERVICE SILENT <http://127.0.0.1:9/x> { ?s ?p ?x } } }",
    "SELECT * FROM <http://127.0.0.1:9/x> WHERE { ?s ?p ?o }",
    "SELECT * FROM NAMED <http://127.0.0.1:9/x> WHERE { GRAPH ?g { ?s ?p ?o } }",
    "ASK { ?s ?p ?o }",
    "INSERT DATA { <http://a> <http://b> <http://c> }",
])
def test_refused(query, g):
    with pytest.raises(Exception):
        check(query, g)


def test_too_many_rows(g, monkeypatch):
    monkeypatch.setattr(sparql, "MAX_ROWS", 100)
    with pytest.raises(RuntimeError, match="more than 100 rows"):
        run_query("SELECT * WHERE { ?a ?p ?o . ?b ?q ?r }", g)              # 20 x 20 = 400 rows
