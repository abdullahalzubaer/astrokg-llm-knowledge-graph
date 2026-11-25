"""Controlled vocabulary of experiments (vocab/experiments.yaml)."""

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
