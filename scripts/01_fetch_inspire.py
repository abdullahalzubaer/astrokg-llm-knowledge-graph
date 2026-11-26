"""Step 1: fetch astroparticle physics papers from INSPIRE-HEP.

For each of the 10 experiments in vocab/experiments.yaml:
  1. search INSPIRE for papers of its collaboration since 2016, newest first;
  2. keep a paper only if it has an abstract (>= 50 words) and INSPIRE labels it with this experiment;
  3. stop at N_TEST + N_TRAIN papers.
Then split each experiment's papers at random (fixed seed): N_TEST for the benchmark, N_TRAIN for QLoRA.

Outputs:
  data/raw/<experiment>_page<k>.json  raw API answers (re-runs read these instead of calling the API again)
  data/papers.jsonl                   one paper per line
  data/fetch_meta.json                date, query, counts

Run:  .venv/bin/python scripts/01_fetch_inspire.py          (add --refresh to call the API again)
"""

import argparse
import json
import random
import re
import time
from datetime import date
from pathlib import Path

import httpx

from astrokg.vocab import canonical_from_inspire, load_experiments

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
API = "https://inspirehep.net/api/literature"
FIELDS = "control_number,titles,abstracts,earliest_date,document_type,accelerator_experiments,collaborations,keywords,arxiv_eprints"
QUERY = 'collaboration:"{collab}" and de > 2015'   # de = earliest date of the record
N_TEST, N_TRAIN = 25, 80
PAGE_SIZE, MAX_PAGES = 100, 5
MIN_ABSTRACT_WORDS = 50
SEED = 42


def fetch_page(client: httpx.Client, experiment: str, collab: str, page: int, refresh: bool) -> dict:
    """One page of search results; cached in data/raw/ so the dataset can be rebuilt without the API."""
    path = RAW_DIR / f"{re.sub(r'[^A-Za-z0-9]', '', experiment)}_page{page}.json"
    if path.exists() and not refresh:
        return json.loads(path.read_text())
    params = {"q": QUERY.format(collab=collab), "size": PAGE_SIZE, "page": page, "sort": "mostrecent", "fields": FIELDS}
    for attempt in range(3):
        try:
            resp = client.get(API, params=params)
            resp.raise_for_status()
            break
        except httpx.HTTPError:
            if attempt == 2:
                raise
            time.sleep(5)
    time.sleep(1)  # be polite to the INSPIRE servers
    path.write_text(resp.text)
    return resp.json()


def pick_abstract(meta: dict) -> tuple[str, str | None]:
    """Prefer the arXiv abstract; otherwise take the first one. Collapse whitespace. Returns (text, source): the
    source decides whether the abstract may be republished (INSPIRE terms: CC0 only for arXiv and CERN, D12)."""
    abstracts = meta.get("abstracts", [])
    chosen = next((a for a in abstracts if a.get("source") == "arXiv"), abstracts[0] if abstracts else {})
    return " ".join(chosen.get("value", "").split()), chosen.get("source")


def to_paper(meta: dict, experiments: dict) -> dict:
    """Keep only the fields we need, with gold experiment labels mapped to canonical names."""
    inspire_exps = sorted({e.get("legacy_name", "") for e in meta.get("accelerator_experiments", [])} - {""})
    gold = sorted({c for c in (canonical_from_inspire(n, experiments) for n in inspire_exps) if c})
    arxiv = meta.get("arxiv_eprints", [])
    abstract, abstract_source = pick_abstract(meta)
    return {
        "inspire_id": meta["control_number"],
        "title": meta["titles"][0]["title"],
        "abstract": abstract,
        "abstract_source": abstract_source,            # arXiv, SISSA, IOP, ... (D12)
        "year": int(meta["earliest_date"][:4]) if meta.get("earliest_date") else None,
        "document_type": (meta.get("document_type") or [None])[0],
        "arxiv_id": arxiv[0]["value"] if arxiv else None,
        "gold_experiments": gold,                      # canonical names, only experiments in our vocabulary
        "inspire_experiments": inspire_exps,           # raw INSPIRE labels (may include others)
        "collaborations": [c["value"] for c in meta.get("collaborations", [])],
        "keywords": [k["value"] for k in meta.get("keywords", []) if k.get("value")],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--refresh", action="store_true", help="call the API again instead of using data/raw/")
    args = parser.parse_args()

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    experiments = load_experiments()
    seen: set[int] = set()   # a joint paper (e.g. IceCube + Fermi-LAT) is kept once, for the first experiment
    papers, counts = [], {}

    with httpx.Client(timeout=60, headers={"User-Agent": "AstroKG research project (INSPIRE API)"}) as client:
        for experiment, info in experiments.items():
            kept = []
            for page in range(1, MAX_PAGES + 1):
                hits = fetch_page(client, experiment, info["collaboration"], page, args.refresh)["hits"]["hits"]
                for hit in hits:
                    paper = to_paper(hit["metadata"], experiments)
                    if paper["inspire_id"] in seen:
                        continue
                    if len(paper["abstract"].split()) < MIN_ABSTRACT_WORDS or experiment not in paper["gold_experiments"]:
                        continue
                    seen.add(paper["inspire_id"])
                    kept.append(paper)
                if len(kept) >= N_TEST + N_TRAIN or len(hits) < PAGE_SIZE:
                    break
            kept = kept[: N_TEST + N_TRAIN]

            random.Random(SEED).shuffle(kept)
            for i, paper in enumerate(kept):
                paper["query_experiment"] = experiment
                paper["split"] = "test" if i < N_TEST else "train"
            papers.extend(kept)
            counts[experiment] = len(kept)
            print(f"{experiment:14s} {len(kept):4d} papers")

    with open(ROOT / "data" / "papers.jsonl", "w") as f:
        for paper in papers:
            f.write(json.dumps(paper, ensure_ascii=False) + "\n")
    old = ROOT / "data" / "fetch_meta.json"
    fetched = (json.loads(old.read_text())["fetched"] if old.exists() and not args.refresh
               else date.today().isoformat())                 # a rebuild from data/raw/ keeps the fetch date
    meta = {
        "fetched": fetched, "api": API, "query": QUERY, "per_experiment": counts,
        "n_test": sum(p["split"] == "test" for p in papers), "n_train": sum(p["split"] == "train" for p in papers),
        "rules": f"abstract >= {MIN_ABSTRACT_WORDS} words; labelled with the queried experiment; seed {SEED}",
    }
    (ROOT / "data" / "fetch_meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    print(f"total {len(papers)} papers: {meta['n_test']} test, {meta['n_train']} train -> data/papers.jsonl")


if __name__ == "__main__":
    main()
