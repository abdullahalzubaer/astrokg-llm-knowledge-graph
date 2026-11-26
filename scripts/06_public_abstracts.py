"""Step 6: the abstracts that may be republished, for the public repository and demo.

INSPIRE's terms of use (help.inspirehep.net/knowledge-base/terms-of-use/, point 5): its metadata is CC0, but
abstracts only "if abstracts.source is 'arXiv' or 'CERN'". data/papers.jsonl holds all abstracts and stays out of
git; this script writes only the CC0 ones to data/public/abstracts_cc0.jsonl (committed). Free, offline.

    .venv/bin/python scripts/06_public_abstracts.py
"""

import json
from collections import Counter

from astrokg.llm import ROOT

CC0_SOURCES = {"arXiv", "CERN"}
OUT = ROOT / "data" / "public" / "abstracts_cc0.jsonl"


def main():
    papers = [json.loads(line) for line in (ROOT / "data" / "papers.jsonl").read_text().splitlines()]
    public = [p for p in papers if p["abstract_source"] in CC0_SOURCES]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w") as f:
        for p in sorted(public, key=lambda p: p["inspire_id"]):
            f.write(json.dumps({"inspire_id": p["inspire_id"], "abstract": p["abstract"],
                                "abstract_source": p["abstract_source"]}, ensure_ascii=False) + "\n")
    kept_out = Counter(str(p["abstract_source"]) for p in papers if p["abstract_source"] not in CC0_SOURCES)
    print(f"{len(public)} of {len(papers)} abstracts are CC0 (arXiv, CERN) -> {OUT.relative_to(ROOT)}")
    print("not republished:", ", ".join(f"{s} {n}" for s, n in kept_out.most_common()))


if __name__ == "__main__":
    main()
