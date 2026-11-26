"""Endpoint routing (endpoints.yaml) and pydantic-ai models for every listed LLM."""

import os

os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")  # no startup banner in the terminal

from dataclasses import dataclass
from pathlib import Path

import yaml
from dotenv import load_dotenv
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai import OpenAIProvider
from pydantic_ai.settings import ModelSettings

ROOT = Path(__file__).resolve().parents[2]
ENDPOINTS_FILE = ROOT / "endpoints.yaml"
TIMEOUT_S = 300  # per request; gpt-oss-120b reasons before answering


@dataclass(frozen=True)
class Endpoint:
    model: str  # key in endpoints.yaml, used in code and logs
    model_id: str  # name sent to the API
    endpoint: str
    base_url: str
    token_env: str
    no_cache: bool
    temperature: bool = True  # False: the model rejects sampling parameters


def get_endpoint(model: str, path: Path = ENDPOINTS_FILE) -> Endpoint:
    """Look up a model in endpoints.yaml. Raises KeyError if it is not listed."""
    cfg = yaml.safe_load(path.read_text())
    entry = (cfg.get("models") or {}).get(model)
    if entry is None:
        raise KeyError(f"Model '{model}' is not listed in {path}; add it under `models:`.")
    ep = cfg["endpoints"][entry["endpoint"]]
    return Endpoint(model=model, model_id=entry.get("model_id", model), endpoint=entry["endpoint"],
                    base_url=ep["base_url"], token_env=ep["token_env"], no_cache=bool(ep.get("no_cache")),
                    temperature=not entry.get("no_temperature", False))


def list_models(path: Path = ENDPOINTS_FILE, include_paid: bool = False) -> list[str]:
    """Models in endpoints.yaml; models on a paid endpoint only if include_paid."""
    cfg = yaml.safe_load(path.read_text())
    return [m for m, e in (cfg.get("models") or {}).items()
            if include_paid or not cfg["endpoints"][e["endpoint"]].get("paid")]


def build_model(model: str) -> tuple[OpenAIChatModel, ModelSettings]:
    """pydantic-ai model for an OpenAI-compatible endpoint, plus fixed settings (temperature 0 where allowed, timeout)."""
    load_dotenv(ROOT / ".env")
    ep = get_endpoint(model)
    api_key = os.environ.get(ep.token_env)
    if not api_key:
        raise RuntimeError(f"{ep.token_env} is not set in .env")
    provider = OpenAIProvider(base_url=ep.base_url, api_key=api_key)
    settings = ModelSettings(timeout=TIMEOUT_S)
    if ep.temperature:
        settings["temperature"] = 0.0
    if ep.no_cache:
        settings["extra_body"] = {"cache": {"no-cache": True}}
    return OpenAIChatModel(ep.model_id, provider=provider), settings
