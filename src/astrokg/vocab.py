"""Controlled vocabulary of experiments (vocab/experiments.yaml)."""

import re
from pathlib import Path

import yaml

VOCAB_FILE = Path(__file__).resolve().parents[2] / "vocab" / "experiments.yaml"


def load_experiments(path: Path = VOCAB_FILE) -> dict:
    """Return {canonical name: {collaboration, inspire_names, aliases, messengers}}."""
    with open(path) as f:
        return yaml.safe_load(f)


def canonical_from_inspire(inspire_name: str, experiments: dict) -> str | None:
    """Map an INSPIRE experiment label (e.g. 'KM3Net') to its canonical name, or None if not in the vocabulary."""
    name = inspire_name.strip().upper()
    for canonical, info in experiments.items():
        if name in info["inspire_names"]:
            return canonical
    return None


# Generic words dropped before matching, so "the IceCube Collaboration" or "ANTARES neutrino telescope" still match.
GENERIC = {"the", "collaboration", "experiment", "observatory", "telescope", "telescopes", "detector", "array",
           "neutrino", "gamma-ray"}


def normalise(name: str) -> str:
    """Lower case, hyphens as spaces, generic words and trailing detector sizes dropped ('ORCA6' -> 'orca')."""
    name = re.sub(r"[\d-]+$", "", name.strip())   # ORCA6, ARCA8-19-21: KM3NeT detector stages
    words = name.lower().replace("’", "'").replace("-", " ").split()
    return " ".join(w for w in words if w not in GENERIC)


def canonical_from_alias(name: str, experiments: dict) -> str | None:
    """Map a name written by an LLM (e.g. 'IceCube Neutrino Observatory') to its canonical name, or None.

    A name with brackets is tried without them and by the bracket content:
    'High Altitude Water Cherenkov (HAWC) Observatory' -> 'HAWC'."""
    m = re.search(r"\(([^)]*)\)", name)
    candidates = [name] if not m else [re.sub(r"\s*\([^)]*\)", "", name), m.group(1)]
    for cand in candidates:
        key = normalise(cand)
        for canonical, info in experiments.items():
            if key in {normalise(a) for a in [canonical, *info["aliases"]]}:
                return canonical
    return None
