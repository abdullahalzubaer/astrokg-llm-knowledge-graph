[README](../README.md)

# Basics: astroparticle physics for non-physicists

Simple answers to my questions while building AstroKG. Newest question at the end.

---

## 1. What is an "experiment", and what are IceCube, Pierre Auger, Fermi-LAT?

**Experiment** = a very large detector or telescope that catches things arriving from space. It is built and run
by a big team of scientists (a **collaboration**, often hundreds to thousands of people), so its papers are
signed by the whole team, e.g. "IceCube Collaboration".

**What do they catch?** Three kinds of "messengers" from space:

| Messenger | In simple words |
|---|---|
| **Gamma rays** | Light, but with extremely high energy (far beyond X-rays) |
| **Neutrinos** | Tiny "ghost" particles that pass through almost everything, even the whole Earth |
| **Cosmic rays** | Charged particles (mostly atomic nuclei) flying through space at nearly the speed of light |

Each messenger tells something about violent places in the universe: exploding stars, black holes, etc.

**The 10 experiments in AstroKG:**

| Experiment | Catches | Where | One line |
|---|---|---|---|
| IceCube | neutrinos | South Pole | Light sensors frozen in one cubic kilometre of ice |
| KM3NeT | neutrinos | Mediterranean Sea | Light sensors deep in the sea |
| ANTARES | neutrinos | Mediterranean Sea | Older sea detector (switched off 2022), followed by KM3NeT |
| H.E.S.S. | gamma rays | Namibia | Telescopes that see the faint flash a gamma ray makes in the air |
| MAGIC | gamma rays | La Palma, Spain | Same idea as H.E.S.S. |
| VERITAS | gamma rays | Arizona, USA | Same idea as H.E.S.S. |
| HAWC | gamma rays | Mexico | Big water tanks instead of telescopes |
| LHAASO | gamma rays, cosmic rays | China | Very large detector array high in the mountains |
| Pierre Auger | cosmic rays | Argentina | Detectors spread over 3,000 km², for the highest-energy cosmic rays |
| Fermi-LAT | gamma rays | in space | A telescope on a satellite |

**Fermi-LAT**: *LAT* = Large Area Telescope, the main instrument on NASA's **Fermi** satellite (named after the
physicist Enrico Fermi). Unlike the others it flies in space and watches the whole sky all the time, so many
papers of the other experiments compare their results with Fermi-LAT.

**Why it matters for AstroKG:** the LLM reads an abstract and answers "which experiment's data does this paper
use, and what messenger does it study?" These names are exactly what it must find.

---

## 2. Short definitions (from the technical report)

| Term | In simple words |
|---|---|
| **Experiment, collaboration** | A detector and the international team that runs it and publishes its results |
| **Source** | An object in the sky that sends out particles, e.g. the Crab Nebula |
| **Messenger** | The kind of particle that brings information from a source to Earth |
| **RDF, SKOS** | Web standards for storing facts (RDF) and vocabularies (SKOS), readable by common tools |
| **SIMBAD** | The reference database of astronomical objects, which gives each object one identifier |
