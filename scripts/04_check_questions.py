"""Check the Q2 test questions before any LLM sees them (docs/step4_questions.md, D6, W6).

Every correct query must (1) run, (2) give a non-empty answer, and (3) give the same answer as a second,
independent count in plain Python straight from the raw files (LLM answers, papers, SIMBAD cache, vocabulary), with
no graph and no SPARQL. Top lists must have no tie at the cut. Prints each question with its answer, for the
owner's check. Free, offline.

    .venv/bin/python scripts/04_check_questions.py
"""

import json
from collections import Counter, defaultdict
from pathlib import Path

import yaml
from rdflib import SKOS, Graph, Literal, URIRef

from astrokg.vocab import canonical_from_alias, load_experiments

ROOT = Path(__file__).resolve().parents[1]
QUESTIONS = ROOT / "questions" / "q2_v1.yaml"
RUN = ROOT / "runs" / "extract" / "extract_v1" / "Qwen__Qwen3.6-35B-A3B-FP8.jsonl"


# ---------- the raw facts, without the graph ----------

experiments = load_experiments()
papers = {p["inspire_id"]: p for p in map(json.loads, (ROOT / "data" / "papers.jsonl").read_text().splitlines())}
rows = {}
for line in RUN.read_text().splitlines():
    r = json.loads(line)
    rows[r["inspire_id"]] = r                                       # last line per paper
simbad = json.loads((ROOT / "graph" / "simbad_cache.json").read_text())

uses, mentions, studies = defaultdict(set), defaultdict(set), defaultdict(set)
spellings = defaultdict(set)                                        # source key -> names the LLM used
for pid, r in rows.items():
    if not r["ok"]:
        continue
    for name in r["output"]["uses_data_from"]:
        if c := canonical_from_alias(name, experiments):
            uses[pid].add(c)
    for name in r["output"]["mentions"]:
        if c := canonical_from_alias(name, experiments):
            mentions[pid].add(c)
    for name in r["output"]["sources"]:
        name = name.strip()
        if name:
            key = ("simbad", simbad[name]["main_id"]) if simbad.get(name) else ("name", name.lower())
            studies[pid].add(key)
            spellings[key].add(name)
detects = {e: set(info["messengers"]) for e, info in experiments.items()}
year = {pid: str(p["year"]) for pid, p in papers.items()}
inspire = {pid: set(p["gold_experiments"]) for pid, p in papers.items()}


def src(key):                                                       # a source, as the set of its names
    return frozenset(spellings[key])


def named(name):                                                    # source keys with this name, case ignored
    return {k for k, names in spellings.items() if name.lower() in {n.lower() for n in names}}


def top(counter, k):                                                # top k, refusing a tie at the cut
    ranked = counter.most_common()
    assert len(ranked) > k - 1 and (len(ranked) == k or ranked[k - 1][1] > ranked[k][1]), f"tie at {k}: {ranked[:k+2]}"
    return [x for x, _ in ranked[:k]]


def count_papers(pred):
    return {(sum(1 for pid in papers if pred(pid)),)}


def per(items):                                                     # {(x, n)} without zero rows
    return {(x, n) for x, n in items.items() if n}


crab, mrk421, txs, gc, sun = named("crab nebula"), named("markarian 421"), named("txs 0506+056"), named("galactic center"), named("sun")
gamma = {e for e, m in detects.items() if "gamma ray" in m}
nu = {e for e, m in detects.items() if "neutrino" in m}
by_messenger = Counter()
for pid in papers:
    for m in {m for e in uses[pid] for m in detects[e]}:
        by_messenger[m] += 1

EXPECTED = {
    "q01": count_papers(lambda p: "IceCube" in uses[p]),
    "q02": count_papers(lambda p: {"H.E.S.S.", "Fermi-LAT"} <= uses[p]),
    "q03": {(len({s for p in papers if "VERITAS" in uses[p] for s in studies[p]}),)},
    "q04": count_papers(lambda p: year[p] == "2024"),
    "q05": {(e,) for e in nu},
    "q06": {(e,) for e, m in detects.items() if "cosmic ray" in m},
    "q07": count_papers(lambda p: "Fermi-LAT" in mentions[p]),
    "q08": {(e,) for e in gamma},
    "q09": count_papers(lambda p: "KM3NeT" in inspire[p]),
    "q10": {(len(spellings),)},
    "q11": count_papers(lambda p: studies[p] & crab),
    "q12": {(e,) for p in papers if studies[p] & named("crab") for e in uses[p]},
    "q13": {(e,) for p in papers if studies[p] & mrk421 for e in uses[p]},
    "q14": {(e,) for p in papers if "KM3NeT" in uses[p] for e in mentions[p] - {"KM3NeT"}},
    "q15": {(e,) for p in papers if "Pierre Auger" in uses[p] for e in uses[p] - {"Pierre Auger"}},
    "q16": per(Counter(year[p] for p in papers if "KM3NeT" in uses[p])),
    "q17": count_papers(lambda p: uses[p] & nu),
    "q18": {(src(s),) for s in top(Counter(s for p in papers if "IceCube" in uses[p] for s in studies[p]), 1)},
    "q19": {(y,) for y in top(Counter(year[p] for p in papers if "HAWC" in uses[p]), 1)},
    "q20": {(e,) for p in papers if studies[p] & named("cassiopeia a") for e in uses[p]},
    "q21": {(src(s),) for s in ({s for p in papers if "ANTARES" in uses[p] for s in studies[p]}
                                & {s for p in papers if "KM3NeT" in uses[p] for s in studies[p]})},
    "q22": per(Counter(e for p in papers if studies[p] & txs for e in uses[p])),
    "q23": per(Counter(e for p in papers if "MAGIC" in uses[p] for e in uses[p] - {"MAGIC"})),
    "q24": {(src(s),) for s in top(Counter(s for p in papers if uses[p] & gamma for s in studies[p]), 5)},
    "q25": {(e,) for e in top(Counter(e for p in papers if studies[p] & gc for e in uses[p]), 1)},
    "q26": {(src(s),) for s in ({s for p in papers if uses[p] & nu for s in studies[p]}
                                & {s for p in papers if uses[p] & gamma for s in studies[p]})},
    "q27": {(src(s),) for s, es in
            ((s, {e for p in papers if s in studies[p] for e in uses[p]}) for s in spellings) if len(es) >= 7},
    "q28": count_papers(lambda p: len(uses[p]) >= 2),
    "q29": count_papers(lambda p: "IceCube" in uses[p] and "IceCube" not in inspire[p]),
    "q30": {(e,) for e in experiments if not any(studies[p] & sun and e in uses[p] for p in papers)},
}


# ---------- the queries on the graph ----------

g = Graph().parse(ROOT / "graph" / "astrokg.ttl")


def norm(v):
    """Experiment/messenger -> its name; source -> the set of its names; number -> int; else text."""
    if isinstance(v, URIRef):
        if "/source/" in v:
            return frozenset(str(x) for p in (SKOS.prefLabel, SKOS.altLabel) for x in g.objects(v, p))
        return str(g.value(v, SKOS.prefLabel) or v)
    if isinstance(v, Literal) and isinstance(v.toPython(), int):
        return v.toPython()
    return str(v)


def show(v):
    if isinstance(v, frozenset):
        return sorted(v, key=len)[0] if len(v) == 1 else f"{sorted(v)[0]} (+{len(v) - 1} names)"
    return str(v)


questions = yaml.safe_load(QUESTIONS.read_text())
failed = 0
for q in questions:
    got = {tuple(norm(v) for v in row) for row in g.query(q["sparql"])}
    want = EXPECTED[q["id"]]
    ok = got == want and got and all(v not in (None, "", 0) for row in got for v in row)
    failed += not ok
    answer = "; ".join(sorted(" ".join(show(v) for v in row) for row in got))
    print(f"{'OK ' if ok else 'BAD'} {q['id']} {q['level']:6}  {q['question']}\n      → {answer[:300]}{' …' if len(answer) > 300 else ''}"
          f"  ({len(got)} rows)")
    if not ok:
        print(f"      only in query: {sorted(map(str, got - want))[:5]}\n      only in count: {sorted(map(str, want - got))[:5]}")
print(f"\n{len(questions) - failed}/{len(questions)} questions pass")
