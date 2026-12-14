"""Backend-only configuration; credentials may stay in external secure files."""

import os
from pathlib import Path

from dotenv import load_dotenv


def secret(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value and os.getenv(f"{name}_FILE"):
        value = Path(os.environ[f"{name}_FILE"]).read_text().strip()
    if not value:
        raise ValueError(f"Missing {name}; set it or {name}_FILE on the backend.")
    return value


def load_model():
    from langchain_openai import ChatOpenAI

    load_dotenv()
    return ChatOpenAI(
        model=os.getenv("OPENAI_MODEL", "gpt-5.4-mini"),
        api_key=secret("OPENAI_API_KEY"),
        timeout=60,
        max_retries=1,
        max_tokens=8000,
    )
