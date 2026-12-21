import os
from pathlib import Path
from typing import Literal

import yaml
from langchain_groq import ChatGroq

from _prompt import ANSWER_TOKEN_BUDGET

Importance = Literal["low", "standard", "high"]
IMPORTANCE_LEVELS = ("low", "standard", "high")
CONFIG_PATH = Path(__file__).resolve().parent.parent / "config.yml"


def load_gateway_config(config_path: Path = CONFIG_PATH) -> dict:
    with config_path.open(encoding="utf-8") as config_file:
        config = yaml.safe_load(config_file)

    if not isinstance(config, dict):
        raise ValueError(f"Gateway config must be a YAML mapping: {config_path}")

    models = config.get("models")
    routing = config.get("routing")
    if not isinstance(models, dict) or not isinstance(routing, dict):
        raise ValueError("Gateway config must define 'models' and 'routing' mappings.")

    for importance in IMPORTANCE_LEVELS:
        model = routing.get(importance)
        if not isinstance(model, str) or model not in models:
            raise ValueError(
                f"Routing tier '{importance}' must reference a model in 'models'."
            )

    return config


def get_model_for_importance(
    importance: Importance, config_path: Path = CONFIG_PATH
) -> str:
    if importance not in IMPORTANCE_LEVELS:
        levels = ", ".join(IMPORTANCE_LEVELS)
        raise ValueError(f"Importance must be one of: {levels}.")
    return load_gateway_config(config_path)["routing"][importance]


def get_chat_model(
    importance: Importance,
    *,
    max_tokens: int = ANSWER_TOKEN_BUDGET,
    temperature: float = 0.3,
):
    if max_tokens < 1:
        raise ValueError("max_tokens must be at least 1.")

    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        raise RuntimeError("Set GROQ_API_KEY in the environment or .env file.")

    return ChatGroq(
        model=get_model_for_importance(importance),
        max_tokens=max_tokens,
        temperature=temperature,
        api_key=api_key,
        timeout=15,
        max_retries=2,
    )
