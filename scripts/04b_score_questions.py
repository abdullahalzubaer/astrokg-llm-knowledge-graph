"""Step 4b, Q2: how often does each LLM write a SPARQL query that gives the right answer? (docs/step4_questions.md)

For every model and every test question (questions/q2_v1.yaml): the LLM writes a query (step 4a, with up to two
retries on an invalid query); it is run on the graph, and its answer is compared with the answer of the correct
query (execution accuracy, D8). Raw answers go to runs/sparql/<prompt>/<model>.jsonl; finished questions are skipped,
so an interrupted run continues. Scoring reruns the stored queries on the graph, so it needs no LLM calls.
Free models by default; paid ones only when named (owner's approval).

    .venv/bin/python scripts/04b_score_questions.py --models gpt-oss-120b      # one model
    .venv/bin/python scripts/04b_score_questions.py                            # all free models
    .venv/bin/python scripts/04b_score_questions.py --score-only               # scores from the stored runs
"""

import argparse
import asyncio
import csv
import json
import random

import yaml

from astrokg.llm import ENDPOINTS_FILE, ROOT, list_models
from astrokg.sparql import Scorer, ask, build_agent, load_graph, run_query

QUESTIONS = ROOT / "questions" / "q2_v1.yaml"
RESULTS = ROOT / "results"
LEVELS = ["easy", "medium", "hard"]


def slug(model: str) -> str:
    return model.replace("/", "__")


def last_rows(path) -> dict:
    """Last line per question (a rerun after a network error replaces the earlier line)."""
    rows = {}
    if path.exists():
        for line in path.read_text().splitlines():
            r = json.loads(line)
            rows[r["id"]] = r
    return rows


async def run_model(model, questions, g, prompt, out_dir, concurrency):
    path = out_dir / f"{slug(model)}.jsonl"
    done = {i for i, r in last_rows(path).items() if r["ok"] or r.get("invalid")}   # network errors are retried
    todo = [q for q in questions if q["id"] not in done]
    agent = build_agent(model, g, prompt)
    sem = asyncio.Semaphore(concurrency)

    async def worker(q):
        async with sem:
            row = await ask(agent, q["question"])
        row = {"id": q["id"], "level": q["level"], "model": model, "prompt": prompt, **row}
        row["rows"] = [[v.n3() if v is not None else None for v in r] for r in row["rows"]]   # stored as text
        return row

    with open(path, "a") as f:
        for coro in asyncio.as_completed([worker(q) for q in todo]):
            row = await coro
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            f.flush()
            print(f"  {model:36} {row['id']} {'ok' if row['ok'] else 'no valid query'} ({row['seconds']} s)")
    print(f"{model}: {len(todo)} new, {len(questions) - len(todo)} already done")


def bootstrap(hits: list[int], n: int = 1000, seed: int = 42) -> tuple[float, float]:
    """95% interval of the accuracy, resampling the questions (as in step 2; W1: 30 questions give wide intervals)."""
    rnd = random.Random(seed)
    means = sorted(sum(rnd.choices(hits, k=len(hits))) / len(hits) for _ in range(n))
    return means[int(0.025 * n)], means[int(0.975 * n) - 1]


def error_kind(row, got, want) -> str:
    """Why an answer is wrong: no valid query / right items plus an extra column (W2) / empty / other."""
    if not row["ok"]:
        return "no valid query"
    if len(got) == len(want) and all(any(set(w) < set(r) for r in got) for w in want):
        return "extra column"
    if not got or got == {("0",)}:
        return "empty"
    return "other"


def score(models, questions, g, out_dir):
    scorer = Scorer(g)
    gold = {q["id"]: scorer.answer(run_query(q["sparql"], g)[1]) for q in questions}
    prices = {m: e.get("price", [0.0, 0.0]) for m, e in yaml.safe_load(ENDPOINTS_FILE.read_text())["models"].items()}
    summary, errors, per_question = [], [], {q["id"]: {"id": q["id"], "level": q["level"]} for q in questions}
    for model in models:
        rows = last_rows(out_dir / f"{slug(model)}.jsonl")
        if not rows:
            continue
        hits = {}
        for q in questions:
            r = rows.get(q["id"])
            got = scorer.answer(run_query(r["query"], g)[1]) if r and r["ok"] else set()
            hits[q["id"]] = int(bool(r) and got == gold[q["id"]])
            per_question[q["id"]][model] = hits[q["id"]] if r else ""
            if r and not hits[q["id"]]:
                errors.append({"model": model, "id": q["id"], "level": q["level"],
                               "kind": error_kind(r, got, gold[q["id"]])})
        answered = [rows[q["id"]] for q in questions if q["id"] in rows]
        price_in, price_out = prices.get(model, [0.0, 0.0])
        low, high = bootstrap(list(hits.values()))
        summary.append({
            "model": model,
            "correct": sum(hits.values()), "questions": len(questions),
            "accuracy": round(sum(hits.values()) / len(questions), 3), "ci_low": round(low, 3), "ci_high": round(high, 3),
            **{lv: f"{sum(hits[q['id']] for q in questions if q['level'] == lv)}/"
                   f"{sum(q['level'] == lv for q in questions)}" for lv in LEVELS},
            "valid": sum(r["ok"] for r in answered),
            "retried": sum(r["retries"] > 0 for r in answered),
            "sec_per_question": round(sum(r["seconds"] for r in answered) / max(len(answered), 1), 1),
            "cost_usd": round(sum(r["input_tokens"] * price_in + r["output_tokens"] * price_out for r in answered) / 1e6, 3),
        })
    summary.sort(key=lambda s: -s["accuracy"])

    RESULTS.mkdir(exist_ok=True)
    with open(RESULTS / "q2_questions.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(summary[0]))
        w.writeheader()
        w.writerows(summary)
    with open(RESULTS / "q2_errors.csv", "w", newline="") as f:                     # every wrong answer, by kind
        w = csv.DictWriter(f, fieldnames=["model", "id", "level", "kind"])
        w.writeheader()
        w.writerows(errors)
    with open(RESULTS / "q2_per_question.csv", "w", newline="") as f:              # 1 = right, 0 = wrong
        w = csv.DictWriter(f, fieldnames=["id", "level", *[s["model"] for s in summary]])
        w.writeheader()
        w.writerows(per_question.values())

    print(f"\n| model | correct | accuracy (95% CI) | easy | medium | hard | valid | retried | s/question | cost |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for s in summary:
        print(f"| {s['model']} | {s['correct']}/{s['questions']} | {s['accuracy']:.2f} ({s['ci_low']:.2f}–{s['ci_high']:.2f}) "
              f"| {s['easy']} | {s['medium']} | {s['hard']} | {s['valid']} | {s['retried']} | {s['sec_per_question']} "
              f"| ${s['cost_usd']:.3f} |")
    print("\nwritten: results/q2_questions.csv, q2_per_question.csv, q2_errors.csv")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", default=None, help="default: all free models (paid ones only when named)")
    ap.add_argument("--prompt", default="sparql_v1")
    ap.add_argument("--concurrency", type=int, default=4, help="parallel requests per model")
    ap.add_argument("--score-only", action="store_true", help="no LLM calls; score the stored runs")
    args = ap.parse_args()

    models = args.models or list_models()
    questions = yaml.safe_load(QUESTIONS.read_text())
    g = load_graph()
    out_dir = ROOT / "runs" / "sparql" / args.prompt
    out_dir.mkdir(parents=True, exist_ok=True)

    if not args.score_only:
        async def run_all():
            await asyncio.gather(*(run_model(m, questions, g, args.prompt, out_dir, args.concurrency) for m in models))
        asyncio.run(run_all())
    score(models if args.models else list_models(include_paid=True), questions, g, out_dir)


if __name__ == "__main__":
    main()
