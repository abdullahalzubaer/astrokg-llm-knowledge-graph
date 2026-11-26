[README](../README.md) · Step 2: [extraction + benchmark](step2_extraction.md) →

# Step 1: Fetch INSPIRE-HEP papers

**Goal:** a set of physics papers (title + abstract) where we already know the correct experiment, so we can
later check whether the LLM finds it. Source: INSPIRE-HEP ([D1](#d1)).

`[Dn]` = a design decision, explained at the end. `[Wn]` = a known weakness.

> Api: https://github.com/inspirehep/rest-api-doc

## Tools

| What | Used for |
|---|---|
| INSPIRE-HEP REST API (`https://inspirehep.net/api/literature`) | search papers; free, no key, returns JSON |
| `httpx` (Python) | sends the web requests |
| `vocab/experiments.yaml` | our list of 10 experiments and their names (hand-made) |
| `scripts/01_fetch_inspire.py` | the whole step, one script |

## How it works

```
for each of the 10 experiments:
  1. ask INSPIRE: collaboration:"IceCube" and de > 2015      [D2] [D3]  (100 per page, newest first [D7])
  2. save each answer page to data/raw/                      [D9]
  3. keep a paper only if:  abstract has >= 50 words         [D4]
                            AND INSPIRE labels it with this experiment   [D5]
                            AND we have not kept it already  [D8]
  4. stop at 105 papers                                      [D6]
  5. shuffle (seed 42): 25 -> test, 80 -> train              [D10]
write data/papers.jsonl and data/fetch_meta.json
```

- **Name mapping:** INSPIRE writes `KM3Net` or `KM3NeT`, `HESS`, `AUGER`. `src/astrokg/vocab.py` maps these to one
  official name (`KM3NeT`, `H.E.S.S.`, `Pierre Auger`) using the vocabulary file ([D11](#d11)).
- **Test vs train:** the 250 test papers measure the models (step 2); the 800 train papers are for
  fine-tuning (step 5); the graph (step 3) gets all papers. Test and train never overlap, so the fine-tuned model
  is not tested on papers it has seen.

## One request: what we send, what we get

**We send** one web request (HTTP GET) for one page of search results:

```
https://inspirehep.net/api/literature
  ?q=collaboration:"IceCube" and de > 2015   ← the search (de = earliest date)
  &sort=mostrecent                           ← newest first
  &size=100                                  ← 100 papers per page
  &page=1                                    ← which page (1, 2, ...)
  &fields=titles,abstracts,earliest_date,... ← only these fields (else INSPIRE sends authors, references, ...)
```

**We get** JSON with one page of papers (real example, shortened; → = field it becomes in `papers.jsonl`):

```
{"hits": {"total": 777,                     ← all papers that match the search
          "hits": [ ...100 papers... ]},    ← this page
 "links": {"next": "...page=2..."}}

one paper:
"metadata": {
  "control_number": 3226579,                               → inspire_id
  "titles":    [{"source": "arXiv", "title": "Measurement of the Neutrino Spectrum ..."}],
  "abstracts": [{"source": "arXiv", "value": "We present the first measurement ..."}],  → abstract, abstract_source
  "earliest_date": "2026-11-09",                           → year
  "document_type": ["article"],
  "accelerator_experiments": [{"legacy_name": "ICECUBE"}], → gold_experiments (after name mapping)
  "collaborations": [{"value": "IceCube"}],
  "arxiv_eprints": [{"value": "2611.12220", "categories": ["astro-ph.HE", ...]}]}
```

One request = 100 papers. Every experiment needed 2 pages (not all of the first 100 pass the filters) →
**20 requests in total**, one file each in `data/raw/`.

## What we got

**`data/papers.jsonl`**: 1,050 lines, one paper per line (JSON). Example (abstract cut):

```json
{"inspire_id": 2945034,
 "title": "Prospects for sub-GeV astrophysical neutrino detection with IceCube",
 "abstract": "The IceCube Neutrino Observatory is currently the largest ...",
 "abstract_source": "arXiv",
 "year": 2025, "document_type": "conference paper", "arxiv_id": "2507.08569",
 "gold_experiments": ["IceCube"], "inspire_experiments": ["ICECUBE"],
 "collaborations": ["IceCube"], "keywords": [],
 "query_experiment": "IceCube", "split": "test"}
```

| Field | Meaning |
|---|---|
| `inspire_id` | the paper's number on INSPIRE (inspirehep.net/literature/2945034) |
| `title`, `abstract`, `year` | the text the LLM will read; the arXiv version of the abstract if there is one |
| `abstract_source` | where the abstract comes from (arXiv, SISSA, IOP, ...): decides if it may be republished ([D12](#d12)) |
| `document_type` | `article` (journal) or `conference paper` |
| `gold_experiments` | **the correct answer**: INSPIRE's labels, official names, only our 10 experiments ([W3](#w3)) |
| `inspire_experiments` | INSPIRE's labels as they are (can include others, e.g. `CTAO`, `LIGO`) |
| `keywords` | INSPIRE's topic words, e.g. `neutrino: flux` (only half of the papers have them) |
| `query_experiment` | which search found the paper |
| `split` | `test` or `train` |

**`data/raw/`**: 20 files, the API pages exactly as INSPIRE sent them (`IceCube_page1.json`, ...).
**`data/fetch_meta.json`**: date, query, rules, papers per experiment (to rebuild the same dataset).

## Numbers

- 1,050 papers = 10 experiments × 105; 250 test, 800 train; years 2017–2026; median abstract 167 words.
- 1,018 papers (97 %) name their own experiment in title or abstract → roughly the best recall an LLM can reach ([W4](#w4)).
- 687 conference papers, 363 journal articles ([W2](#w2)); 78 papers have more than one experiment label.

## Run it again

```bash
.venv/bin/python scripts/01_fetch_inspire.py            # uses data/raw/, same result
.venv/bin/python scripts/01_fetch_inspire.py --refresh  # asks INSPIRE again (newer papers may change it)
```

---

## Design decisions

<a id="d1"></a>**D1. Why INSPIRE-HEP.** It is the literature database of the particle and astroparticle physics
community (run by CERN, DESY, Fermilab and others; DESY is a Physics-LLM partner). Free API, no key, and many
records carry experiment labels made by people, so we get correct answers without labelling by hand.

| Alternative | Why not |
|---|---|
| arXiv API | no experiment labels: we would have to label by hand (not possible without physics knowledge) |
| NASA ADS | needs an API key; how complete its instrument tags are was not checked |
| OpenAlex / Semantic Scholar | only broad topics, no experiment labels |

<a id="d2"></a>**D2. Why search per collaboration.** Most papers have no experiment label (0 of 100 recent
astro-ph.HE papers; 143 of 4,580 from 2022). Papers written by a collaboration almost always have one ([W1](#w1)).

<a id="d3"></a>**D3. Why since 2016.** Recent papers, and still 199–777 papers per experiment, far more than we need.
A practical choice, not a strict rule.

<a id="d4"></a>**D4. Why at least 50 words.** Removes empty or very short abstracts (e.g. errata) with too little
text to extract from. In practice the shortest kept abstract has 60 words.

<a id="d5"></a>**D5. Why only papers labelled with the experiment.** We need the correct answer for every paper. A
collaboration paper is not always labelled (e.g. Pierre Auger: 21 of the first 25), so we check.

<a id="d6"></a>**D6. Why 105 per experiment.** 25 test papers each = 250, enough to compare models and cheap to run
for every model; 80 train papers each = 800, enough for a small fine-tuning run. Equal numbers per experiment
keep the data balanced.

<a id="d7"></a>**D7. Why newest first.** A simple, fixed order. Side effect: many recent conference papers ([W2](#w2)).

<a id="d8"></a>**D8. Why skip papers already kept.** Joint papers (e.g. IceCube + Fermi-LAT) appear in two searches;
keeping them twice would count them twice and could put one paper in both test and train.

<a id="d9"></a>**D9. Why save the raw pages.** INSPIRE changes every day. With the saved pages the script rebuilds the
exact same dataset, and we can check what INSPIRE really sent.

<a id="d10"></a>**D10. Why a fixed random seed (42).** The test/train split is random but the same every run.

<a id="d11"></a>**D11. Why a vocabulary file (`vocab/experiments.yaml`).** The same experiment has many names (INSPIRE:
`KM3Net` / `KM3NeT`, `HESS`; abstracts: "High Energy Stereoscopic System"; the LLM: "IceCube Neutrino
Observatory"). A computer treats each spelling as a different thing, so a correct answer would be scored wrong and
the graph would get two nodes for one telescope. The file gives one official name per experiment and lists its
other names. The posting calls this a *controlled vocabulary*.

```yaml
H.E.S.S.:                                   # official name
  collaboration: "H.E.S.S."                 # INSPIRE search term             (step 1)
  inspire_names: ["HESS"]                   # INSPIRE's label                 (step 1)
  aliases: ["H.E.S.S.", "HESS", "High Energy Stereoscopic System"]   # names in abstracts  (step 2)    
  messengers: [gamma ray]                   # what it detects: graph edge     (step 3)
```

<a id="d12"></a>**D12. Which abstracts may be republished.** INSPIRE's metadata is CC0 (public domain), but abstracts
only "if abstracts.source is 'arXiv' or 'CERN'" (terms of use, point 5). So `abstract_source` is kept: 588 of the
1,050 abstracts are from arXiv. All are used to build the graph; only these 588 are republished
(`scripts/06_public_abstracts.py` → `data/public/abstracts_cc0.jsonl`). `data/papers.jsonl` stays out of git and
is rebuilt by this script from `data/raw/`.

## Weaknesses

<a id="w1"></a>**W1.** Most INSPIRE papers have no experiment label, so we only use collaboration papers: the sample
is not typical of astroparticle physics as a whole.

<a id="w2"></a>**W2.** 2/3 are conference papers (big ICRC conference in 2021, 2023, 2025), short and written by the
collaboration itself.

<a id="w3"></a>**W3.** A label names the paper's own experiment, not every experiment it mentions. If the LLM finds
"Fermi-LAT" in an IceCube paper it may be right but look wrong → precision is only approximate (step 2 counts
how many such names do appear in the abstract).

<a id="w4"></a>**W4.** 32 papers never name (one of) their labelled experiments in title or abstract. The label is still known
(INSPIRE sets it from the paper's metadata, e.g. the author list), but the LLM can only guess or infer it from hints
("KM3-230213A" is a KM3NeT event, paper 3167115). They lower the best possible recall; 6 are in the test set.

---

## Interview

**One sentence (accurate, defensible):**
> "I used httpx to call the INSPIRE REST API, with paging, simple retries and a pause between requests, and
> cached the raw responses so the dataset can be rebuilt."

Not "rate limiting": the code only pauses 1 s after each request; a "too many requests" (429) answer is retried
like any other error.

**Possible questions, short answers:**

| Question | Answer |
|---|---|
| How did you get the data? | The sentence above: 20 requests, 1,050 papers from 10 experiments |
| Why INSPIRE, not arXiv? | Experiment labels made by people → correct answers without hand labelling ([D1](#d1)) |
| Where does your ground truth come from? How good is it? | INSPIRE's experiment labels; reliable for the paper's own experiment, not for others it mentions ([W3](#w3)) |
| How do you avoid test papers leaking into fine-tuning? | Separate test/train split, joint papers kept once ([D8](#d8)), fixed seed ([D10](#d10)) |
| Can someone reproduce your dataset? | Yes: raw API pages saved, `fetch_meta.json`, fixed seed ([D9](#d9)) |
| Is the sample representative? | No: only collaboration papers, mostly conference papers ([W1](#w1), [W2](#w2)) |
| What if the API fails? | 3 attempts, 5 s wait between them; 1 s pause after every request |
| What would you improve? | Proper 429 handling (wait as long as INSPIRE asks), full texts from arXiv, balance by year and paper type, a domain expert checks a sample |

---

## Short version

**Why:** to check whether an LLM finds a paper's experiment, we need papers whose correct answer is already known.
Labelling by hand would need physics expertise, so we use labels someone else made.

**Where from:** INSPIRE-HEP, the paper database of the particle physics community (run by CERN, DESY, Fermilab and
others). People there label many papers with their experiment (e.g. `ICECUBE`). That label is our ground truth.

**What we did:**
1. Chose 10 experiments: neutrino telescopes (IceCube, KM3NeT, ANTARES), gamma-ray telescopes (H.E.S.S., MAGIC,
   VERITAS, HAWC, LHAASO, Fermi-LAT), cosmic rays (Pierre Auger).
2. For each, asked the INSPIRE API for the collaboration's papers from 2016 on, newest first (20 requests in total).
3. Kept a paper only if its abstract has at least 50 words, INSPIRE labels it with that experiment, and it is not
   already kept (joint papers would appear twice).
4. Stopped at 105 papers per experiment: 1,050 papers.
5. Split each experiment's papers at random (fixed seed): 25 test + 80 train → 250 test papers to score the LLMs,
   800 train papers for the optional fine-tuning. The graph (step 3) gets all 1,050.
6. Saved INSPIRE's raw answers, so the same dataset can be rebuilt.

**The vocabulary** (`vocab/experiments.yaml`): one experiment has many names ("HESS", "H.E.S.S.", "High Energy
Stereoscopic System"); a computer treats each spelling as a different thing. The file gives each experiment one
official name and lists its other spellings. Every step uses it, already this one (INSPIRE writes `HESS`, `KM3Net`).

**Weaknesses:**
- Only collaboration papers, two thirds conference papers: not typical of the field.
- INSPIRE labels only the paper's own experiment, not every experiment it mentions.
- 32 papers never name their own experiment in title or abstract: the label is known, but hard to extract.

**Interview line:** *"I took 1,050 papers from the INSPIRE-HEP API and used INSPIRE's human-made experiment labels
as ground truth, so I didn't have to label anything by hand."*
