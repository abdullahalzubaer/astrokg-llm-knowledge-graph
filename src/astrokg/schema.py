"""What the LLM must return for one abstract (step 2). The JSON schema of `Extraction` is sent to the model."""

from typing import Literal

from pydantic import BaseModel, Field, field_validator

Messenger = Literal["neutrino", "gamma ray", "cosmic ray", "gravitational wave"]


def _clean(names: list[str]) -> list[str]:
    """Strip spaces, drop empty strings and duplicates, keep order."""
    out: list[str] = []
    for n in names:
        n = n.strip()
        if n and n not in out:
            out.append(n)
    return out


class Extraction(BaseModel):
    uses_data_from: list[str] = Field(
        description="Experiments or telescopes whose own data or results the paper presents, e.g. 'IceCube'.")
    mentions: list[str] = Field(
        description="Other experiments or telescopes only named in the abstract, not the paper's own data.")
    messengers: list[Messenger] = Field(
        description="Particles or signals the paper studies.")
    sources: list[str] = Field(
        description="Named astrophysical objects or source classes, e.g. 'Crab Nebula', 'TXS 0506+056', 'blazars'.")

    @field_validator("uses_data_from", "mentions", "sources")
    @classmethod
    def clean(cls, v: list[str]) -> list[str]:
        return _clean(v)
