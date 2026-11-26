# AGENTS.md

AstroKG: a weekend project (11/2026) to learn LLM-based information extraction, knowledge graphs and
natural-language-to-Cypher querying on astroparticle physics papers. The owner must be able to **explain every
part in an interview**, so simple and clear beats clever.

**Start here:** `PROGRESS.md`. Read it before working; after every step, update it and add a one-line log entry.
Keep it to one screen: move older log entries to `docs/log.md`. Plan and design: `RESEARCH.md`.

## Rules

- **Simple code.** One script per step (`scripts/0N_*.py`; `0Nb_*` scores step N), plain functions, short
  comments; shared code in `src/astrokg/`. No framework layers. Explain each new concept in one or two lines when it is introduced.
- **Step by step.** Finish, run and check one step with the owner before starting the next; ask before new steps.
- **Short docs.** Every Markdown file fits on one screen; tables and bullets, no long text. `README.md` is the map:
  every doc is linked from it, and each step doc starts with a line linking README, previous and next step.
- **Data.** Never edit `data/` by hand; it is rebuilt by `scripts/01_fetch_inspire.py`. Raw LLM outputs go to
  `runs/` (git-ignored); numbers go to `results/`.
- **LLM calls.** Every model is listed in `endpoints.yaml`; keys only in `.env` (never committed). Prefer free
  endpoints (NHR@FAU, InnKube, self-hosted vLLM); paid calls only with the owner's approval.
- **Prompts** are versioned files in `prompts/`; a changed prompt gets a new version, never an in-place edit
  after a run used it.
- **Numbers** in README or PROGRESS come from a script in `results/`, never typed by hand.
- **Honesty.** Report what failed too; limitations go in `RESEARCH.md`.
- No git commits or pushes unless the owner asks.
