"""Unified async LLM client: Gemini Flash primary + Groq fallback + real token/cost meter.

Uses httpx directly (no heavy SDKs) for fast cold starts on Vercel Python serverless.
"""

from __future__ import annotations

import json
import os
import re
import time
from typing import Any

import httpx

from app.models import CallMetric

# Published indicative per-1M-token USD pricing for transparent cost comparisons
MODEL_PRICING_PER_M: dict[str, tuple[float, float]] = {
    "gemini-3.5-flash-lite": (0.10, 0.40),
    "gemini-3.5-flash": (0.30, 2.50),
    "gemini-3.1-flash-lite": (0.10, 0.40),
    "gemini-flash-lite-latest": (0.10, 0.40),
    "openai/gpt-oss-120b": (0.15, 0.60),
    "openai/gpt-oss-20b": (0.075, 0.30),
    "qwen/qwen3.8-27b": (0.20, 0.40),
}


def est_cost(model: str, prompt_tokens: int, completion_tokens: int) -> float:
    in_rate, out_rate = MODEL_PRICING_PER_M.get(model, (0.30, 1.50))
    return round((prompt_tokens * in_rate + completion_tokens * out_rate) / 1_000_000, 6)


def _gemini_key() -> str:
    return os.getenv("GEMINI_API_KEY") or os.getenv("GEMINI_KEY") or ""


def _groq_key() -> str:
    return os.getenv("GROQ_API_KEY") or os.getenv("GROQ_KEY") or ""


def has_live_provider() -> bool:
    return bool(_gemini_key() or _groq_key())


def configured_providers() -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    if _gemini_key():
        out.append({"provider": "gemini", "model": os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")})
    if _groq_key():
        out.append({"provider": "groq", "model": os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")})
    if os.getenv("IRYS_API_KEY"):
        out.append({"provider": "irys", "model": "irys-long-context"})
    return out


def _extract_json(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)

    candidates = [cleaned]
    match = re.search(r"\{[\s\S]*\}", cleaned)
    if match:
        candidates.append(match.group(0))

    last_err: Exception | None = None
    for cand in candidates:
        # Attempt 1: strict parse
        try:
            return json.loads(cand)
        except json.JSONDecodeError as exc:
            last_err = exc
        # Attempt 2: tolerate literal newlines/control chars inside strings + trailing commas
        repaired = re.sub(r",\s*([}\]])", r"\1", cand)
        try:
            return json.loads(repaired, strict=False)
        except json.JSONDecodeError as exc:
            last_err = exc

    raise ValueError(f"Model did not return valid JSON ({last_err}): {cleaned[:240]}")


async def _call_gemini(
    system_prompt: str,
    user_prompt: str,
    json_mode: bool,
    temperature: float,
    stage: str,
) -> tuple[str, CallMetric]:
    api_key = _gemini_key()
    model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

    gen_config: dict[str, Any] = {"temperature": temperature, "maxOutputTokens": 8192}
    if json_mode:
        gen_config["responseMimeType"] = "application/json"

    payload: dict[str, Any] = {
        "system_instruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
        "generationConfig": gen_config,
    }

    t0 = time.perf_counter()
    async with httpx.AsyncClient(timeout=60.0) as client:
        resp = await client.post(
            url,
            headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
            json=payload,
        )
        resp.raise_for_status()
        data = resp.json()
    latency_ms = int((time.perf_counter() - t0) * 1000)

    candidates = data.get("candidates") or []
    parts = (candidates[0].get("content") or {}).get("parts") or [] if candidates else []
    text = "".join(p.get("text", "") for p in parts).strip()
    if not text:
        raise RuntimeError("Empty response from Gemini API.")

    usage = data.get("usageMetadata") or {}
    pt = int(usage.get("promptTokenCount") or max(1, (len(system_prompt) + len(user_prompt)) // 4))
    ct = int(usage.get("candidatesTokenCount") or max(1, len(text) // 4))
    metric = CallMetric(
        stage=stage,
        provider="gemini",
        model=model,
        prompt_tokens=pt,
        completion_tokens=ct,
        total_tokens=pt + ct,
        latency_ms=latency_ms,
        est_cost_usd=est_cost(model, pt, ct),
    )
    return text, metric


async def _call_groq(
    system_prompt: str,
    user_prompt: str,
    json_mode: bool,
    temperature: float,
    stage: str,
    model_override: str | None = None,
) -> tuple[str, CallMetric]:
    api_key = _groq_key()
    model = model_override or os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
    url = "https://api.groq.com/openai/v1/chat/completions"

    payload: dict[str, Any] = {
        "model": model,
        "temperature": temperature,
        "max_tokens": 4096,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }
    if json_mode:
        payload["response_format"] = {"type": "json_object"}

    t0 = time.perf_counter()
    async with httpx.AsyncClient(timeout=60.0) as client:
        resp = await client.post(
            url,
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json=payload,
        )
        resp.raise_for_status()
        data = resp.json()
    latency_ms = int((time.perf_counter() - t0) * 1000)

    text = ((data.get("choices") or [{}])[0].get("message") or {}).get("content", "").strip()
    if not text:
        raise RuntimeError("Empty response from Groq API.")

    usage = data.get("usage") or {}
    pt = int(usage.get("prompt_tokens") or max(1, (len(system_prompt) + len(user_prompt)) // 4))
    ct = int(usage.get("completion_tokens") or max(1, len(text) // 4))
    metric = CallMetric(
        stage=stage,
        provider="groq",
        model=model,
        prompt_tokens=pt,
        completion_tokens=ct,
        total_tokens=pt + ct,
        latency_ms=latency_ms,
        est_cost_usd=est_cost(model, pt, ct),
    )
    return text, metric


async def generate_text(
    system_prompt: str,
    user_prompt: str,
    stage: str,
    json_mode: bool = False,
    temperature: float = 0.1,
) -> tuple[str, CallMetric]:
    """Call Gemini Flash first, with brief retry & automatic Groq fallback chain on error/429/5xx."""
    import asyncio

    errors: list[str] = []
    if _gemini_key():
        for attempt in range(2):
            try:
                return await _call_gemini(system_prompt, user_prompt, json_mode, temperature, stage)
            except Exception as exc:
                errors.append(f"gemini[{attempt+1}]: {str(exc)[:140]}")
                if attempt == 0:
                    await asyncio.sleep(0.8)
    if _groq_key():
        primary_groq = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
        fallback_models = [primary_groq]
        if primary_groq != "qwen/qwen3.8-27b":
            fallback_models.append("qwen/qwen3.8-27b")
        for qm in fallback_models:
            try:
                return await _call_groq(system_prompt, user_prompt, json_mode, temperature, stage, model_override=qm)
            except Exception as exc:
                errors.append(f"groq[{qm}]: {str(exc)[:140]}")
    raise RuntimeError(
        "No live LLM provider succeeded. Configure GEMINI_API_KEY or GROQ_API_KEY in .env. "
        + (" | ".join(errors) if errors else "")
    )


async def generate_json(
    system_prompt: str,
    user_prompt: str,
    stage: str,
    temperature: float = 0.1,
) -> tuple[dict[str, Any], CallMetric]:
    """Generate and parse strict JSON, automatically retrying with JSON-repair guidance & Groq fallback."""
    safe_sys = (
        system_prompt
        + " CRITICAL: Output valid RFC-8259 JSON only. Escape any double quotes inside string values "
        "(or use single quotes inside quoted contract excerpts). Do not emit trailing commas."
    )
    last_err: Exception | None = None
    for attempt in range(3):
        try:
            raw, metric = await generate_text(
                system_prompt=safe_sys,
                user_prompt=user_prompt,
                stage=stage,
                json_mode=True,
                temperature=temperature if attempt == 0 else 0.0,
            )
            return _extract_json(raw), metric
        except (ValueError, json.JSONDecodeError) as exc:
            last_err = exc
            # On final retry, force Groq's strict JSON mode directly if available
            if attempt == 1 and _groq_key():
                try:
                    raw, metric = await _call_groq(
                        safe_sys, user_prompt, True, 0.0, stage, model_override="openai/gpt-oss-120b"
                    )
                    return _extract_json(raw), metric
                except Exception as g_exc:
                    last_err = g_exc
    raise ValueError(f"Could not obtain valid JSON for '{stage}' after retries: {last_err}")
