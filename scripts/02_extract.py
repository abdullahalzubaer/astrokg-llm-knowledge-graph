"""Step 2: LLM extraction. Each model reads title + abstract and returns an `Extraction` (JSON mode, Pydantic-validated).

pydantic-ai sends the JSON schema as `response_format` (NativeOutput), validates the answer with Pydantic and,
if it is invalid, sends the error back and asks again (at most MAX_RETRIES times). Experiment names are then mapped
onto the controlled vocabulary. One JSONL file per model in runs/extract/<prompt>/; finished papers are skipped,
so an interrupted run continues where it stopped.

    .venv/bin/python scripts/02_extract.py --limit 1                 # smoke test: 1 paper per experiment, all models
    .venv/bin/python scripts/02_extract.py --models gpt-oss-120b     # full test split, one model
"""

import argparse
import asyncio
import json
import time
from pathlib import Path

from pydantic_ai import Agent, NativeOutput, capture_run_messages
from pydantic_ai.messages import ModelResponse

from astrokg.llm import ROOT, build_model, list_models
from astrokg.schema import Extraction
from astrokg.vocab import canonical_from_alias, load_experiments

PAPERS = ROOT / "data" / "papers.jsonl"
MAX_RETRIES = 2  # extra attempts after an invalid answer


def slug(model: str) -> str:
    return model.replace("/", "__")


def map_names(names: list[str], experiments: dict) -> tuple[list[str], list[str]]:
    """Split LLM names into canonical vocabulary names and names outside the vocabulary."""
    canonical, other = [], []
    for n in names:
        c = canonical_from_alias(n, experiments)
        target, value = (canonical, c) if c else (other, n)
        if value not in target:
            target.append(value)
    return canonical, other


def done_ids(path: Path) -> set[int]:
    """Papers already extracted without error (the last line per paper counts)."""
    last = {}
    if path.exists():
        for line in path.read_text().splitlines():
            r = json.loads(line)
            last[r["inspire_id"]] = r["ok"]
    return {i for i, ok in last.items() if ok}


async def extract_one(agent: Agent, model: str, paper: dict, experiments: dict, prompt: str) -> dict:
    row = {"inspire_id": paper["inspire_id"], "model": model, "prompt": prompt}
    text = f"Title: {paper['title']}\n\nAbstract: {paper['abstract']}"
    start = time.monotonic()
    with capture_run_messages() as messages:
        try:
            result = await agent.run(text)
            out: Extraction = result.output
            usage = result.usage
            data, other_data = map_names(out.uses_data_from, experiments)
            mentioned, other_mentioned = map_names(out.mentions, experiments)
            row.update(ok=True, output=out.model_dump(),
                       experiments=data, mentioned=[m for m in mentioned if m not in data],
                       other_experiments=other_data + [o for o in other_mentioned if o not in other_data],
                       requests=usage.requests, input_tokens=usage.input_tokens, output_tokens=usage.output_tokens)
        except Exception as exc:  # invalid after all retries, HTTP error, timeout: recorded, run continues
            row.update(ok=False, error=f"{type(exc).__name__}: {str(exc)[:300]}",
                       requests=sum(isinstance(m, ModelResponse) for m in messages))
    row["retries"] = max(row["requests"] - 1, 0)
    row["seconds"] = round(time.monotonic() - start, 2)
    return row


async def run_model(model: str, papers: list[dict], experiments: dict, prompt: str, out_dir: Path, concurrency: int):
    path = out_dir / f"{slug(model)}.jsonl"
    todo = [p for p in papers if p["inspire_id"] not in done_ids(path)]
    llm, settings = build_model(model)
    agent = Agent(llm, output_type=NativeOutput(Extraction), instructions=(ROOT / "prompts" / f"{prompt}.md").read_text(),
                  model_settings=settings, retries=MAX_RETRIES)
    sem = asyncio.Semaphore(concurrency)

    async def worker(paper):
        async with sem:
            return await extract_one(agent, model, paper, experiments, prompt)

    with open(path, "a") as f:
        for coro in asyncio.as_completed([worker(p) for p in todo]):
            row = await coro
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            f.flush()
    print(f"{model}: {len(todo)} new, {len(papers) - len(todo)} already done")


def summary(models: list[str], papers: list[dict], out_dir: Path):
    ids = {p["inspire_id"] for p in papers}
    print(f"\n{'model':38} {'valid':>9} {'retried':>8} {'failed':>7} {'sec/paper':>10} {'out tok':>8}")
    for model in models:
        last = {}
        path = out_dir / f"{slug(model)}.jsonl"
        if path.exists():
            for line in path.read_text().splitlines():
                r = json.loads(line)
                if r["inspire_id"] in ids:
                    last[r["inspire_id"]] = r
        rows = list(last.values())
        ok = [r for r in rows if r["ok"]]
        sec = sum(r["seconds"] for r in rows) / max(len(rows), 1)
        tok = sum(r["output_tokens"] for r in ok) / max(len(ok), 1)
        print(f"{model:38} {len(ok):>4}/{len(rows):<4} {sum(r['retries'] > 0 for r in rows):>8} "
              f"{len(rows) - len(ok):>7} {sec:>10.1f} {tok:>8.0f}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", default=None, help="default: all free models in endpoints.yaml (paid ones only when named)")
    ap.add_argument("--split", default="test", choices=["test", "train"])
    ap.add_argument("--limit", type=int, default=None, help="only the first N papers per experiment (smoke test)")
    ap.add_argument("--prompt", default="extract_v1")
    ap.add_argument("--concurrency", type=int, default=4, help="parallel requests per model")
    args = ap.parse_args()

    models = args.models or list_models()
    papers = [p for p in map(json.loads, PAPERS.read_text().splitlines()) if p["split"] == args.split]
    if args.limit:
        papers = [p for i, p in enumerate(papers)
                  if sum(q["query_experiment"] == p["query_experiment"] for q in papers[:i]) < args.limit]
    experiments = load_experiments()
    out_dir = ROOT / "runs" / "extract" / args.prompt
    out_dir.mkdir(parents=True, exist_ok=True)

    async def run_all():
        await asyncio.gather(*(run_model(m, papers, experiments, args.prompt, out_dir, args.concurrency)
                               for m in models))

    asyncio.run(run_all())
    summary(models, papers, out_dir)


if __name__ == "__main__":
    main()
