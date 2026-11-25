# PROGRESS

One screen: what is done, what is open, what needs a decision. Plan: `RESEARCH.md`. Old log: `docs/log.md`.

## Steps

| Step | What | Status |
|---|---|---|
| 0 | Repo structure, docs | done |
| 1 | Fetch INSPIRE-HEP papers | done |
| 2 | LLM extraction (Pydantic, JSON mode) | next |
| 3 | Neo4j knowledge graph | open |
| 4 | NL → Cypher | open |
| 5 | Benchmark (Q1, Q2) | open |
| 6 | QLoRA fine-tuning (optional) | open |
| 7 | README results, GitHub | open |
| 8 | Public demo: Streamlit on HF Spaces + Neo4j AuraDB Free (optional) | open |

## Findings

- Data: 1,050 papers (10 experiments × 105): 250 test, 800 train; 2017–2026, median abstract 167 words.
- 97 % of abstracts contain an alias of their own experiment (1,018 / 1,050): roughly the best recall possible.
- 2/3 are conference papers (ICRC proceedings); 78 papers have more than one experiment label.

## Decisions waiting on you

1. Models for steps 2, 4, 5: which free endpoints (NHR@FAU, InnKube, vLLM on Slurm) and which 3–4 models.
2. Before GitHub: commit the abstracts to the repo, or only the fetch script?

## Log (latest; older entries in `docs/log.md`)

Format: `### YYYY-MM-DD`, newest first; `**HH:MM** **Title** — what was done`.

### 2026-11-25

- **22:00** **Step 8 planned** — optional public demo after step 5; capped paid key, read-only queries.

- **21:30** **Step 1 done: 1,050 INSPIRE papers** — `scripts/01_fetch_inspire.py` (cached raw pages in `data/raw/`),
  controlled vocabulary `vocab/experiments.yaml` (INSPIRE spells names differently, e.g. KM3Net / KM3NeT), 1 test.

- **21:00** **Data size checked, basics notes** — INSPIRE has 199–777 labelled papers per experiment since 2016;
  precision check without hand labels: script (name in abstract?) + LLM judge; `docs/basics.md` started (Q1).

- **20:00** **Kickoff** — repo structure modelled on GradeLegal++ (README, AGENTS, PROGRESS, RESEARCH, docs/log);
  INSPIRE API checked: experiment labels exist mainly on collaboration papers.
