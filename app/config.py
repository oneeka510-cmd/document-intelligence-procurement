"""Application configuration and safe environment loading."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[1]

# Support a repo-local .env and the assignment folder used by this workspace.
load_dotenv(PROJECT_ROOT.parent / ".env", override=False)
load_dotenv(PROJECT_ROOT / ".env", override=False)


def huggingface_token() -> str | None:
    """Return the configured token without logging or exposing it."""
    return (
        os.getenv("HUGGINGFACEHUB_API_TOKEN")
        or os.getenv("HF_TOKEN")
        or os.getenv("hf_token")
    )


def huggingface_model() -> str:
    """Model can be changed from .env without editing source code."""
    return os.getenv("HF_MODEL_ID", "Qwen/Qwen3-32B")


def groq_api_key() -> str | None:
    """Return the Groq key without logging or exposing it."""
    return os.getenv("GROQ_API_KEY") or os.getenv("groq_api_key")


def groq_model() -> str:
    """Use a free-plan model with strict structured-output support."""
    return os.getenv("GROQ_MODEL_ID", "openai/gpt-oss-20b")


def groq_narrative_model() -> str:
    """Use a separate model quota for the short management narrative."""
    return os.getenv("GROQ_NARRATIVE_MODEL_ID", "qwen/qwen3.8-27b")


def configured_ai_provider() -> str | None:
    if groq_api_key():
        return "groq"
    if huggingface_token():
        return "huggingface"
    return None


def deterministic_fallback_enabled() -> bool:
    return os.getenv("ALLOW_DETERMINISTIC_FALLBACK", "true").casefold() in {
        "1", "true", "yes", "on"
    }


def public_demo_mode() -> bool:
    """Restrict public deployments to the bundled fictional documents."""
    return os.getenv("PUBLIC_DEMO_MODE", "false").casefold() in {
        "1", "true", "yes", "on"
    }


DEMO_NOTICE = (
    "Demonstration only. All organisations, vendors, documents, specifications, "
    "and financial values are fictional and created for prototype evaluation."
)

