"""Step 2b, Q1: how well does each method find the paper's own experiment? Scored against INSPIRE's labels.

Rules (docs/step2_extraction.md, D9–D12): only `uses_data_from` counts; only our 10 experiments count; a failed
call counts as an empty answer; names are mapped with the current vocabulary from the raw LLM output (not the mapping stored at run
time). Baseline: text search for the vocabulary names in title + abstract, no LLM. No API calls, free.

    .venv/bin/python scripts/02b_score_extraction.py
"""

import csv
import json
import re
import statistics
from pathlib import Path

import yaml

from astrokg.llm import ENDPOINTS_FILE, ROOT
from astrokg.metrics import bootstrap_f1, counts, prf
from astrokg.vocab import canonical_from_alias, load_experiments

PROMPT = "extract_v1"
RUNS = ROOT / "runs" / "extract" / PROMPT
RESULTS = ROOT / "results"
ERRORS = ROOT / "runs" / "score" / PROMPT  # per-paper errors for the error analysis (git-ignored)


def name_patterns(experiments: dict) -> dict:
    """One regex per experiment: any of its names as a whole word, any case."""
    return {c: re.compile("|".join(rf"(?<!\w){re.escape(a)}(?!\w)" for a in [c, *info["aliases"]]), re.I)
            for c, info in experiments.items()}


def text_search(text: str, patterns: dict) -> set:
    return {c for c, pat in patterns.items() if pat.search(text)}


def last_rows(path: Path) -> dict:
    """Last line per paper (a rerun after a timeout replaces the earlier line)."""
    rows = {}
    if path.exists():
        for line in path.read_text().splitlines():
            r = json.loads(line)
            rows[r["inspire_id"]] = r
    return rows


def score(name: str, preds: dict, papers: list, patterns: dict, extra: dict) -> dict:
    rows, errors, fp_total, fp_in_text = [], [], 0, 0
    for p in papers:
        gold, pred = set(p["gold_experiments"]), preds.get(p["inspire_id"], set())
        rows.append(counts(pred, gold))
        fps = pred - gold
        found = text_search(p["title"] + " " + p["abstract"], patterns)
        fp_total += len(fps)
        fp_in_text += len(fps & found)
        if pred != gold:
            errors.append({"inspire_id": p["inspire_id"], "gold": sorted(gold), "pred": sorted(pred),
                           "missed": sorted(gold - pred), "extra": sorted(fps)})
    precision, recall, f1 = prf(rows)
    lo, hi = bootstrap_f1(rows)
    ERRORS.mkdir(parents=True, exist_ok=True)
    with open(ERRORS / f"{name.replace('/', '__')}.jsonl", "w") as f:
        f.writelines(json.dumps(e) + "\n" for e in errors)
    return {"method": name, "precision": round(precision, 3), "recall": round(recall, 3), "f1": round(f1, 3),
            "f1_low": round(lo, 3), "f1_high": round(hi, 3), "papers_wrong": len(errors),
            "extra_names": fp_total, "extra_names_in_abstract": fp_in_text, **extra}


def main():
    experiments = load_experiments()
    patterns = name_patterns(experiments)
    papers = [p for p in map(json.loads, (ROOT / "data" / "papers.jsonl").read_text().splitlines())
              if p["split"] == "test"]
    cfg = yaml.safe_load(ENDPOINTS_FILE.read_text())

    results, per_exp = [], {}
    base = {p["inspire_id"]: text_search(p["title"] + " " + p["abstract"], patterns) for p in papers}
    results.append(score("text search (baseline)", base, papers, patterns,
                         {"failures": 0, "sec_per_paper": 0.0, "cost_usd": 0.0}))
    per_exp["text search (baseline)"] = base

    for model, entry in cfg["models"].items():
        rows = last_rows(RUNS / f"{model.replace('/', '__')}.jsonl")
        if not rows:
            continue
        preds = {}
        for i, r in rows.items():
            if r["ok"]:
                mapped = (canonical_from_alias(n, experiments) for n in r["output"]["uses_data_from"])
                preds[i] = {c for c in mapped if c}
        ids = {p["inspire_id"] for p in papers}
        price_in, price_out = entry.get("price", [0.0, 0.0])
        ok = [r for i, r in rows.items() if i in ids and r["ok"]]
        cost = sum(r["input_tokens"] * price_in + r["output_tokens"] * price_out for r in ok) / 1e6
        extra = {"failures": len(ids) - len(preds.keys() & ids),
                 "sec_per_paper": round(statistics.median(r["seconds"] for i, r in rows.items() if i in ids), 1),
                 "cost_usd": round(cost, 2)}
        results.append(score(model, preds, papers, patterns, extra))
        per_exp[model] = preds

    RESULTS.mkdir(exist_ok=True)
    with open(RESULTS / "q1_extraction.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(results[0]))
        w.writeheader()
        w.writerows(results)

    # recall per experiment: of the papers INSPIRE labels with experiment X, how many did the method find?
    with open(RESULTS / "q1_recall_per_experiment.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["experiment", *per_exp])
        for exp in experiments:
            gold_ids = [p["inspire_id"] for p in papers if exp in p["gold_experiments"]]
            w.writerow([exp] + [round(sum(exp in preds.get(i, set()) for i in gold_ids) / len(gold_ids), 2)
                                for preds in per_exp.values()])

    print("| Method | Precision | Recall | F1 (95 % interval) | sec/paper | Cost |")
    print("|---|---|---|---|---|---|")
    for r in [results[0]] + sorted(results[1:], key=lambda r: -r["f1"]):
        print(f"| {r['method']} | {r['precision']:.3f} | {r['recall']:.3f} | {r['f1']:.3f} ({r['f1_low']:.3f}–"
              f"{r['f1_high']:.3f}) | {r['sec_per_paper']} | ${r['cost_usd']:.2f} |")
    print("\nFailures:", {r["method"]: r["failures"] for r in results if r["failures"]})
    print("Extra names (not INSPIRE's label) that do appear in the abstract:",
          {r["method"]: f"{r['extra_names_in_abstract']}/{r['extra_names']}" for r in results})


if __name__ == "__main__":
    main()
