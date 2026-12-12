"""Thin wrapper around the Anthropic SDK.

Design rule for every kit: math and decisions happen in code, Claude writes
words (explanations, drafts, narratives) and maps messy inputs to structure.

If no credentials are available the helpers return None, and each kit falls
back to a plain template, so the app still demos offline.
"""
from __future__ import annotations

import json
import os

from .config import load_config

try:
    import anthropic
except ImportError:  # pragma: no cover
    anthropic = None

_client = None


def available() -> bool:
    """True when the SDK is installed and some credential is configured."""
    if anthropic is None:
        return False
    if os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"):
        return True
    # `ant auth login` stores a profile the SDK picks up without env vars.
    return os.path.isdir(os.path.expanduser("~/.config/anthropic"))


def _get_client():
    global _client
    if _client is None:
        _client = anthropic.Anthropic()
    return _client


def _request(system: str, prompt: str, max_tokens: int | None, output_config: dict):
    cfg = load_config()["claude"]
    kwargs = dict(
        model=cfg["model"],
        max_tokens=max_tokens or cfg.get("max_tokens", 4000),
        system=system,
        messages=[{"role": "user", "content": prompt}],
        output_config=output_config,
    )
    client = _get_client()
    if cfg.get("server_side_fallbacks", True):
        resp = client.beta.messages.create(
            betas=["server-side-fallback-2026-07-01"], fallbacks="default", **kwargs
        )
    else:
        resp = client.messages.create(**kwargs)
    if resp.stop_reason == "refusal":
        raise RuntimeError("Claude declined this request.")
    return "".join(b.text for b in resp.content if b.type == "text")


def ask_text(system: str, prompt: str, max_tokens: int | None = None) -> str | None:
    """Return Claude's text answer, or None when Claude is unavailable."""
    if not available():
        return None
    effort = load_config()["claude"].get("effort", "low")
    return _request(system, prompt, max_tokens, {"effort": effort})


def ask_json(system: str, prompt: str, schema: dict, max_tokens: int | None = None):
    """Return a dict that matches `schema` (JSON Schema), or None when unavailable."""
    if not available():
        return None
    effort = load_config()["claude"].get("effort", "low")
    text = _request(
        system,
        prompt,
        max_tokens,
        {"effort": effort, "format": {"type": "json_schema", "schema": schema}},
    )
    return json.loads(text)


def org_system_prompt(role: str) -> str:
    org = load_config()["org"]
    return (
        f"You work alongside the staff of {org['name']} ({org['region']}). {role}\n"
        f"Voice: {org['tone']}. Use only the numbers and facts you are given; "
        "never invent statistics, names or commitments. Keep it short."
    )
