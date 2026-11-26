"""Step 4a: ask the graph a question in plain English (docs/step4_questions.md).

The LLM writes a SPARQL query (prompt: prompts/sparql_v1.md); it is checked (valid, SELECT only) and run on
graph/astrokg.ttl. An invalid query goes back to the LLM with the error, once. Prints the query and the answer table.
An empty answer because of a name the graph does not have (e.g. a typo) gets a hint: "Did you mean ...?" (W4).
Free models only, unless a paid one is named (owner's approval).

    .venv/bin/python scripts/04_ask.py "Which experiments have papers on the Crab Nebula?"
    .venv/bin/python scripts/04_ask.py "How many papers use IceCube data?" --model gpt-oss-120b
"""

import argparse
import asyncio

from astrokg.sparql import ask, build_agent, is_empty, load_graph, suggest_names, table


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("question")
    ap.add_argument("--model", default="Qwen/Qwen3.6-35B-A3B-FP8", help="a model from endpoints.yaml")
    ap.add_argument("--prompt", default="sparql_v1")
    args = ap.parse_args()

    g = load_graph()
    row = asyncio.run(ask(build_agent(args.model, g, args.prompt), args.question, g))
    print(f"Query ({args.model}, {row['seconds']} s, {row['retries']} retries):\n{row['query']}\n")
    print(table(row["vars"], row["rows"], g) if row["ok"] else f"No answer: {row['error']}")
    if row["ok"] and is_empty(row["rows"]):
        for name, close in suggest_names(row["query"], g).items():
            print(f'\nThe graph has no name "{name}".'
                  + (f" Did you mean: {', '.join(close)}?" if close else " Nothing with a similar spelling either."))


if __name__ == "__main__":
    main()
