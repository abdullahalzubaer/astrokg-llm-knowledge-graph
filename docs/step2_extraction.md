[README](../README.md) · ← [Step 1: data](step1_data.md) · [Step 3: graph](step3_graph.md) →

# Step 2: LLM extraction and its benchmark (Q1)

**Goal:** each LLM reads title + abstract and returns, as validated JSON, which experiments the paper uses, which it
only mentions, which messengers and which sources it studies (2a). Then we score every LLM against INSPIRE's labels
and a text search without LLM, and pick the best model for the graph (2b). Results: in the report (LaTeX).

`[Dn]` = design decision, `[Bn]` = background, `[Wn]` = weakness; all at the end.

## Tools

| What | Used for |
|---|---|
| pydantic-ai + Pydantic | JSON mode, validation, retry ([D4](#d4)) |
| `endpoints.yaml`, `src/astrokg/llm.py` | which model runs where; keys from `.env` ([D7](#d7)) |
| `src/astrokg/schema.py` | the answer format `Extraction` ([D5](#d5)) |
| `prompts/extract_v1.md` | instructions to the model (versioned) |
| `scripts/02_extract.py` | 2a: the LLM calls |
| `scripts/02b_score_extraction.py`, `src/astrokg/metrics.py` | 2b: the scores (no API calls, seconds) |

## 2a. Extraction

```
for each model:                                   (all models at the same time, 4 requests per model)
  for each paper not yet done:                    [D8]
    send instructions + title + abstract, JSON schema as response_format    [D4] [D6]
    Pydantic checks the answer; invalid → error sent back, ask again (max 2) [D4]
    map experiment names onto the vocabulary      [D1] [D5]
    write one line to runs/extract/extract_v1/<model>.jsonl (answer, tokens, seconds, retries or error)
```

Who runs what: 8 models × 250 test papers (benchmark) [D3]; afterwards the best model × 800 train papers (graph).

**One call.** We send the instructions, `Title: … Abstract: …`, and the JSON schema of `Extraction` as
`response_format`. We get:

```json
{"uses_data_from": ["MAGIC"], "mentions": ["Gammapy"], "messengers": ["gamma ray"], "sources": ["Crab Nebula"]}
```

## 2b. Benchmark (Q1): does the model find the paper's own experiment?

```
for each method (text-search baseline [D9], 8 LLMs):
  for each of the 250 test papers:
    prediction = experiments in `uses_data_from`, mapped with the current vocabulary   [D10] [D11]
    compare with INSPIRE's label: correct / extra / missed
  precision, recall, F1 over all papers together; 95 % interval for F1   [D12]
write results/q1_extraction.csv, results/q1_recall_per_experiment.csv
```

**The three measures.** INSPIRE says **IceCube**; the model says **IceCube + Fermi-LAT**:
- Precision = correct / named = 1/2: does the model add wrong ones?
- Recall = correct / should find = 1/1: does it miss ones?
- F1 = both in one number. The 95 % interval shows how much F1 would vary with other papers; if two intervals
  overlap a lot, neither model is clearly better.

---

## Design decisions

### Extraction (2a)

<a id="d1"></a>**D1. A name becomes an alias only if INSPIRE has no separate label for it.** "IceCube Upgrade",
"IceTop" → IceCube; "IceCube-Gen2", "AugerPrime" → not aliases (INSPIRE labels `IceCube-Gen2`, `AUGERPRIME`).
Our correct answers are INSPIRE's labels, so the vocabulary follows INSPIRE ([B1](#b1)).

<a id="d2"></a>**D2. Reasoning left on.** Some models reason before answering (Qwen, DeepSeek: ~2,000 tokens per
abstract). We keep each model's default, as people use it, and report the time per paper.

<a id="d3"></a>**D3. All models on the 250 test papers only.** The benchmark needs only the test papers. The 800
train papers are extracted once, by the best model: its answers become the graph (step 3) and the QLoRA training data
(step 5). The graph may contain test papers: it is not training data.

```
2a:            8 models × 250 test papers    → 2b: benchmark, choose the best model
after 2b:      best model × 800 train papers → graph (step 3), QLoRA data (step 5)
```

<a id="d4"></a>**D4. pydantic-ai with NativeOutput (JSON mode).** The schema goes to the server as `response_format`;
the server forces the answer into it. Pydantic then checks it and, if invalid, pydantic-ai sends the error back and
asks again. pydantic-ai's default would use tool calling instead; NativeOutput is real JSON mode.

<a id="d5"></a>**D5. Experiments as free text, messengers as a fixed list.** Experiment names are open (the model may
write "Swift" or "XMM-Newton"), then mapped onto the vocabulary; names outside it are kept as "other". Messengers
are a closed list of 4 values. This difference matters: only the closed list caused failures ([W1](#w1)).

<a id="d6"></a>**D6. Temperature 0 where allowed.** Same answer every run as far as possible. The Claude models reject
sampling parameters and run with their default (`no_temperature` in `endpoints.yaml`).

<a id="d7"></a>**D7. No LiteLLM.** All endpoints speak the OpenAI API (NHR@FAU and InnKube run a LiteLLM gateway
themselves). Routing as in GradeLegal++: every model listed in `endpoints.yaml`, an unlisted model is an error.
Paid endpoints (OpenRouter) run only when a model is named explicitly with `--models`.

<a id="d8"></a>**D8. One file per model, resumable.** A finished paper is skipped; a failed one is tried again on the
next run. An interrupted run continues where it stopped.

### Benchmark (2b)

<a id="d9"></a>**D9. Text-search baseline.** Like Ctrl+F: an experiment counts as found if one of its vocabulary names
appears in title + abstract. No LLM. It shows how much the LLM adds beyond keyword matching (it cannot tell "own
data" from "only mentioned").

<a id="d10"></a>**D10. Only `uses_data_from` counts; only our 10 experiments.** INSPIRE labels the paper's own
experiment. Swift, LIGO etc. are ignored: we have no correct answers for them. Messengers and sources are not scored.

<a id="d11"></a>**D11. Names mapped again at scoring time.** From the raw answer, with the current vocabulary, so later
vocabulary fixes need no new model calls. A failed call (timeout) counts as an empty answer.

<a id="d12"></a>**D12. Micro F1 with a bootstrap interval.** Counts summed over all papers, then P/R/F1. Interval:
draw the 250 papers again with replacement 1,000 times (seed 42), take the middle 95 % of the F1 values.

## Background

<a id="b1"></a>**B1. IceCube Upgrade vs IceCube-Gen2.** Both names appear in the abstracts (Upgrade in 16, Gen2 in 7),
e.g. *"the IceCube Upgrade is expected to be installed in less than a year"* (paper 2944160).

| | IceCube Upgrade | IceCube-Gen2 |
|---|---|---|
| What is it? | 7 new detector cables *inside* today's IceCube, same collaboration. Like a new lens on the same telescope | a planned, much larger **new** observatory, not built yet |
| Own INSPIRE label? | **no**: papers about it are labelled `ICECUBE` | **yes**: `IceCube-Gen2` |
| Example | "Physics potential of the IceCube Upgrade…" → `ICECUBE` | "A prototype station of the IceCube-Gen2 Surface Array at the Pierre Auger Observatory" → `AUGER`, `IceCube-Gen2`, not `ICECUBE` |

- **Why Upgrade counts as IceCube:** otherwise a model writing "IceCube Upgrade" is scored as wrong although it is
  right in substance, and the graph gets two nodes for one detector (step 1, D11).
- **What we lose:** the graph cannot tell Upgrade papers from other IceCube papers; fine, it models whole experiments.
- **Why Gen2 does not:** counted as IceCube, the Auger paper above would get "IceCube" although INSPIRE says it is
  not an IceCube paper.

<a id="b2"></a>**B2. LLMs can infer an experiment the text does not name, but rarely.** Paper 3167115 names only the
event "KM3-230213A"; 4 of 8 models still answered KM3NeT (training knowledge; text search cannot). Of the 9 test
labels not named in the text, the models inferred at most this one, except Claude Haiku, which also listed the
telescopes of a famous M87 campaign (4 right, plus 6 not in our list) (ad-hoc check, 11/2026). A few "unnamed" ones are
only formatting (`\textit{Fermi}-LAT`), which text search misses too.

## Weaknesses

<a id="w1"></a>**W1. A fixed list can trap the model.** In multi-wavelength papers (X-ray, radio telescopes) the model
wanted to write "X-rays" as a messenger. JSON mode allowed only the 4 values, so it wrote "gamma ray" again and
again until the timeout. Fix for a next version: a maximum list length (`max_length`) and messenger = photon /
neutrino / cosmic ray / gravitational wave with a separate wavelength band.

<a id="w2"></a>**W2. The vocabulary was extended after looking at test outputs** (IceTop, ORCA6, names in brackets).
The same for every method, so the comparison stays fair, but scores may be slightly optimistic.

<a id="w3"></a>**W3. Precision is understated.** INSPIRE labels the main experiment only. If a model names Fermi-LAT in
an IceCube paper, it may be right. The script counts how many such "extra" names do appear in the abstract.

<a id="w4"></a>**W4. Best model chosen on the same 250 papers it is scored on**, so its score is slightly optimistic.

<a id="w5"></a>**W5. 25 papers per experiment.** Enough for a ranking with intervals, not for fine differences.

---

## Interview

**One sentence:**
> "I benchmarked eight LLMs, open and commercial, on extracting experiments from 250 physics abstracts against
> INSPIRE's curated labels, with a keyword baseline and bootstrap confidence intervals."

| Question | Answer |
|---|---|
| Did you compare against a simple baseline? | Yes, text search over the vocabulary names ([D9](#d9)) |
| Where does the ground truth come from? | INSPIRE's experiment labels, made by people ([W3](#w3) for its limit) |
| Why micro F1? | Each paper can have several experiments; summing first weights every decision equally |
| How do you know two models really differ? | Bootstrap interval; overlapping intervals → no clear winner ([D12](#d12)) |
| What would you do with more time? | LLM judge or expert check for precision, more papers per experiment, fresh test set for the chosen model ([W4](#w4)) |

---

## Short version

**2a. The LLM fills in a form.** For each paper it reads title + abstract and returns:
which experiment's data the paper **uses**, which it only **mentions**, what is detected (messenger) and which sky
objects (sources). The server must answer in exactly this form (JSON mode); Pydantic checks it, and a bad answer
is sent back once more. The vocabulary turns every spelling into one official name.

**Who:** 8 models (6 free on university servers, 2 paid Claude) on the 250 test papers; the winner (Qwen3.6, free)
then on the 800 train papers.

**2b. We score it.** Only "uses" is compared with INSPIRE's label:
- Precision: of the experiments it named, how many are right?
- Recall: of the right ones, how many did it find?
- F1: both in one number, with a 95 % interval (overlapping intervals = no clear winner).

Baseline: plain text search for the names (no LLM).

**What we found** (numbers: [report](../report/report.pdf)):
- Text search finds almost everything but also counts every mention → low precision.
- LLMs tell "used" from "mentioned" → higher precision and higher F1. That is their advantage.
- The best models are about equal; Qwen3.6 was chosen: top F1 and free. The smallest model is worse than text search.
- Rarely, an LLM names an experiment the text does not (KM3-230213A → KM3NeT, [B2](#b2)).

**Weaknesses:** INSPIRE labels only the main experiment (some "wrong" extras are right); vocabulary and winner
were tuned on the same test papers; a fixed messenger list made some models loop until the time-out.

**Interview line:** *"I benchmarked eight LLMs on extracting experiments from 250 abstracts against INSPIRE's labels,
with a keyword baseline. The LLMs beat keywords through precision: they tell a paper's own data from a mention."*
