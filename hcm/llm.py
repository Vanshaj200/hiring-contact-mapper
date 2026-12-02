"""Optional LLM refinement of the predicted hiring-manager title.

Opt-in only. Sends public JD text only. Keys come from environment variables, never files.
Providers: anthropic, groq, nvidia, deepseek (OpenAI-compatible), ollama (local, no key).
"""

from __future__ import annotations

import json
import os
import urllib.request

PROVIDERS = {
    "anthropic": {
        "url": "https://api.anthropic.com/v1/messages",
        "key": "ANTHROPIC_API_KEY",
        "model": "claude-sonnet-5-5",
    },
    "groq": {
        "url": "https://api.groq.com/openai/v1/chat/completions",
        "key": "GROQ_API_KEY",
        "model": "llama-3.3-70b-versatile",
    },
    "nvidia": {
        "url": "https://integrate.api.nvidia.com/v1/chat/completions",
        "key": "NVIDIA_API_KEY",
        "model": "meta/llama-3.1-70b-instruct",
    },
    "deepseek": {
        "url": "https://api.deepseek.com/v1/chat/completions",
        "key": "DEEPSEEK_API_KEY",
        "model": "deepseek-chat",
    },
    "ollama": {
        "url": "http://localhost:11434/v1/chat/completions",
        "key": None,
        "model": "llama3.1",
    },
}

PROMPT = (
    "You read a public job description. Return ONLY JSON with keys "
    '"predicted_manager_title" (string) and "reasoning" (short string). '
    "Base it only on clues in the text (team, seniority, 'reports to'). Do not name people.\n\n"
    "Rule-based guess: {guess}\n\nJD:\n{jd}"
)


def _post(url: str, headers: dict, body: dict, timeout: int = 60) -> dict:
    req = urllib.request.Request(url, json.dumps(body).encode(), headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310
        return json.load(r)


def refine(
    jd_text: str, guess: str, provider: str, model: str | None = None, post=_post, env=os.environ
) -> dict:
    if provider not in PROVIDERS:
        raise ValueError(f"Unknown provider '{provider}'. Choose from {sorted(PROVIDERS)}")
    cfg = PROVIDERS[provider]
    key = env.get(cfg["key"], "") if cfg["key"] else ""
    if cfg["key"] and not key:
        raise RuntimeError(f"Set {cfg['key']} in your environment to use {provider}.")
    model = model or env.get("HCM_LLM_MODEL") or cfg["model"]
    prompt = PROMPT.format(guess=guess, jd=jd_text[:8000])
    headers = {"Content-Type": "application/json"}
    if provider == "anthropic":
        headers |= {"x-api-key": key, "anthropic-version": "2023-06-01"}
        resp = post(
            cfg["url"],
            headers,
            {"model": model, "max_tokens": 400, "messages": [{"role": "user", "content": prompt}]},
        )
        text = resp["content"][0]["text"]
    else:
        if key:
            headers["Authorization"] = f"Bearer {key}"
        resp = post(
            cfg["url"],
            headers,
            {"model": model, "temperature": 0, "messages": [{"role": "user", "content": prompt}]},
        )
        text = resp["choices"][0]["message"]["content"]
    start, end = text.find("{"), text.rfind("}")
    data = json.loads(text[start : end + 1])
    return {
        "predicted_manager_title": str(data.get("predicted_manager_title", "")),
        "reasoning": str(data.get("reasoning", "")),
        "provider": provider,
        "model": model,
    }
