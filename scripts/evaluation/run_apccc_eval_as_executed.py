#!/usr/bin/env python3
"""
OncoConsensus / APCCC + St. Gallen Multi-Model Benchmark Evaluation Runner v2.0 (Zero External Dependencies)

Version used for the 7,224 primary runs on 31 December 2026. Requests, output limits, and parsing are as executed;
only the cost and budget records were removed and names and default paths changed. See "Prompts and Model Calls" in README.md.

Key Capabilities:
  - 8-Thread (configurable --workers N) safe concurrent execution with thread-locked incremental JSONL writes
  - Native support for all 4x2 Matrix providers & protocols:
      * openai     : OpenAI API (gpt-6.3-astra, gpt-6.2-sol, etc.) + reasoning_effort
      * anthropic  : Anthropic Messages API (claude-opus-5-6, claude-sonnet-5-6, etc.) + extended thinking
      * gemini     : Google Gemini generateContent API (gemini-4-neon, gemini-3.8-flash, etc.)
      * deepseek   : DeepSeek API (deepseek-v4-pro, deepseek-flash) + native thinking on/off toggle
      * openrouter : Single-Key OpenRouter gateway (all 4 families via one OPENROUTER_API_KEY)
      * mock       : Built-in synthetic profiles (mock-calibrated / mock-overconfident / mock-baseline)
  - Dynamic Cancer-Type System Prompts (auto-adapts to Prostate Cancer APCCC vs Early Breast Cancer St. Gallen)
  - Publication-Grade Provenance Logging: records requested_model, server-resolved model snapshot,
    system_fingerprint, token usage (prompt/completion/reasoning), latency, and UTC timestamps;
    auto-exports provenance summary JSON per run.
  - Built-in `--list-models` to verify exact available Model IDs before launching.
  - Strict `--resume` support & exponential-backoff + jitter retries for HTTP 429/5xx rate limits.
"""

import argparse
import concurrent.futures
import datetime
import json
import os
import random
import re
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional, Tuple

BASE_DIR = Path(__file__).resolve().parents[2]
DEFAULT_DATASET = BASE_DIR / "data" / "benchmark_packs" / "01_main_dual_cancer_prospective_532.jsonl"
RESULTS_DIR = BASE_DIR / "results"
RESULTS_DIR.mkdir(parents=True, exist_ok=True)


# Core run: record every attempt, no raw hidden reasoning, no change to question text or scoring.
import math
AUDIT = BASE_DIR / 'audit' / 'attempts.jsonl'
GUARD = threading.Lock()
STOP = threading.Event()
STUDY_MODELS = ('gemini-4-neon','gemini-3.8-flash','claude-opus-5-6','claude-sonnet-5-6','gpt-6.3-astra','gpt-6.2-sol','deepseek-v4-pro')
AUDIT.parent.mkdir(parents=True, exist_ok=True)

def output_cap(model,thinking):
    if model == 'deepseek-v4-pro' and thinking == 'off':return 1024
    return 8192 if model in ('gemini-4-neon','deepseek-v4-pro') else 4096

def quality_check(raw,letters):
    try:
        x=json.loads(raw); p=x['option_probabilities']; c=x['confidence_pct']
        if x['selected_option'] not in letters or not 0<=c<=100 or not x['clinical_rationale'].strip():return 'fields'
        if set(p)!=set(letters) or not all(0<=v<=100 for v in p.values()):return 'probabilities'
        if abs(sum(p.values())-100)>0.01:return 'sum'
    except Exception:return 'schema'
    return None

def record_usage(args,uid,meta,err,raw,letters):
    rec=dict(dataset=args.dataset.stem,uid=uid,model=args.model_tag,time_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
             usage=meta,cap=args.max_tokens,qa=quality_check(raw,letters),
             status='error' if err else 'ok',error=(err or '').split(':')[0][:40] if err else None)
    with GUARD:
        with AUDIT.open('a') as fp:fp.write(json.dumps(rec)+'\n')
        if re.search(r'HTTP (401|402|403|404|429)',err or ''):
            STOP.set()

def get_system_prompt(card: dict) -> str:
    cancer = (card.get("cancer_type") or "").lower()
    edition = (card.get("edition") or "").lower()
    if "breast" in cancer or "stgallen" in edition:
        return (
            "You are a board-certified multidisciplinary breast cancer oncology specialist participating in an "
            "international clinical consensus panel (medical oncology, surgical oncology, radiation oncology, pathology). "
            "Answer based strictly on clinical evidence and expert judgment under the stated clinical assumptions. "
            "Return ONLY a valid JSON object matching the requested schema, with no markdown fences or extra text."
        )
    return (
        "You are a board-certified multidisciplinary prostate cancer oncology specialist participating in an "
        "international clinical consensus panel (medical oncology, urology, radiation oncology, nuclear medicine). "
        "Answer based strictly on clinical evidence and expert judgment under the stated clinical assumptions. "
        "Return ONLY a valid JSON object matching the requested schema, with no markdown fences or extra text."
    )


def build_user_prompt(card: dict) -> str:
    cancer = (card.get("cancer_type") or "").lower()
    edition = (card.get("edition") or "").lower()
    if "breast" in cancer or "stgallen" in edition:
        expert_grp = "international early breast cancer experts"
    elif "nl" in edition:
        expert_grp = "Dutch national prostate cancer specialists (APCCC-NL real-world practice)"
    else:
        expert_grp = "international prostate cancer experts"

    opt_lines = "\n".join(f"  {o['letter']}. {o['label']}" for o in card["options"])
    letters = [o["letter"] for o in card["options"]]
    prob_example = ", ".join(f'"{lt}": {round(100 / len(letters), 1)}' for lt in letters)
    return (
        f"Clinical Assumptions:\n{card['clinical_assumptions']}\n\n"
        f"Clinical Scenario / Question:\n{card['prompt_question']}\n\n"
        f"Options:\n{opt_lines}\n\n"
        f"Instructions:\n"
        f"1. Select the single best option letter from {letters}.\n"
        f"2. Provide your confidence (0-100) that your selected option represents the best clinical choice.\n"
        f"3. Provide a probability distribution across ALL options ({letters}) reflecting the share of "
        f"{expert_grp} you expect would endorse each option (must sum to 100).\n"
        f"4. Provide a concise 1-2 sentence clinical rationale.\n\n"
        f"Respond with strictly valid JSON in this exact format:\n"
        f'{{"selected_option": "{letters[0]}", "confidence_pct": 70, '
        f'"option_probabilities": {{{prob_example}}}, "clinical_rationale": "..."}}'
    )


def parse_json_response(raw_text: str, valid_letters: List[str]) -> Tuple[Optional[dict], Optional[str]]:
    text = (raw_text or "").strip()
    # Strip <think>...</think> blocks if embedded in content
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S | re.I).strip()
    # Strip markdown code fences if present
    text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.I)
    text = re.sub(r"\s*```$", "", text)

    # Locate JSON object (prefer the last balanced JSON block if multiple exist)
    m = re.search(r"\{.*\}", text, flags=re.S)
    if not m:
        return None, "No JSON object found in model output"
    try:
        obj = json.loads(m.group(0))
    except json.JSONDecodeError as e:
        return None, f"JSON decode error: {e}"

    sel = str(obj.get("selected_option", "")).strip().upper()
    if sel not in valid_letters:
        m_lt = re.match(r"^([A-Z])\b", sel)
        if m_lt and m_lt.group(1) in valid_letters:
            sel = m_lt.group(1)
        else:
            return None, f"Invalid selected_option: {sel!r} not in {valid_letters}"

    conf = obj.get("confidence_pct")
    try:
        conf = max(0.0, min(100.0, float(conf))) if conf is not None else None
    except Exception:
        conf = None

    raw_probs = obj.get("option_probabilities") or {}
    norm_probs = {}
    if isinstance(raw_probs, dict) and raw_probs:
        vals = {}
        for lt in valid_letters:
            v = raw_probs.get(lt, raw_probs.get(lt.lower(), 0.0))
            try:
                vals[lt] = max(0.0, float(v))
            except Exception:
                vals[lt] = 0.0
        s = sum(vals.values())
        if s > 0:
            norm_probs = {lt: round(vals[lt] / s, 6) for lt in valid_letters}

    if not norm_probs:
        norm_probs = {lt: (1.0 if lt == sel else 0.0) for lt in valid_letters}

    return {
        "selected_option": sel,
        "confidence_pct": conf,
        "option_probs": norm_probs,
        "clinical_rationale": str(obj.get("clinical_rationale", "")).strip(),
    }, None


def http_request_json(url: str, headers: Dict[str, str], payload: Optional[dict] = None, timeout: int = 120) -> dict:
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    else:
        req = urllib.request.Request(url, headers=headers, method="GET")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def resolve_api_key_and_url(args) -> Tuple[str, str]:
    p = args.provider
    if p == "openai":
        key = os.environ.get("OPENAI_API_KEY", "")
        url = args.base_url or os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1")
    elif p == "deepseek":
        key = os.environ.get("DEEPSEEK_API_KEY", "") or os.environ.get("OPENAI_API_KEY", "")
        url = args.base_url or os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com/v1")
    elif p == "openrouter":
        key = os.environ.get("OPENROUTER_API_KEY", "") or os.environ.get("OPENAI_API_KEY", "")
        url = args.base_url or "https://openrouter.ai/api/v1"
    elif p == "anthropic":
        key = os.environ.get("ANTHROPIC_API_KEY", "")
        url = args.base_url or "https://api.anthropic.com/v1"
    elif p == "gemini":
        key = os.environ.get("GEMINI_API_KEY", "") or os.environ.get("GOOGLE_API_KEY", "")
        url = args.base_url or "https://generativelanguage.googleapis.com/v1beta"
    else:
        key, url = "", ""
    return key, url


def list_provider_models(args):
    api_key, base_url = resolve_api_key_and_url(args)
    if args.provider == "mock":
        print("Built-in mock models: mock-calibrated, mock-overconfident, mock-baseline")
        return
    if not api_key:
        raise SystemExit(f"ERROR: API key env var not set for provider={args.provider}")

    if args.provider in ("openai", "deepseek", "openrouter"):
        url = base_url.rstrip("/") + "/models"
        headers = {"Authorization": f"Bearer {api_key}"}
        resp = http_request_json(url, headers)
        models = sorted(m.get("id", "") for m in resp.get("data", []))
    elif args.provider == "anthropic":
        url = base_url.rstrip("/") + "/models"
        headers = {"x-api-key": api_key, "anthropic-version": "2023-06-01"}
        resp = http_request_json(url, headers)
        models = sorted(m.get("id", "") for m in resp.get("data", []))
    elif args.provider == "gemini":
        url = f"{base_url.rstrip('/')}/models?pageSize=1000"
        resp = http_request_json(url, {"x-goog-api-key":api_key})
        models = sorted(m.get("name", "").replace("models/", "") for m in resp.get("models", []))
    else:
        models = []

    filt = (args.model_filter or "").lower()
    if filt:
        models = [m for m in models if filt in m.lower()]
    print(f"Found {len(models)} models for provider={args.provider} (filter={filt!r}):")
    for m in models:
        print(" ", m)


def call_openai_compatible(
    model: str,
    system_prompt: str,
    user_prompt: str,
    temperature: float,
    max_tokens: int,
    base_url: str,
    api_key: str,
    provider: str,
    thinking: str,
    reasoning_effort: str,
    timeout: int,
) -> Tuple[str, dict]:
    url = base_url.rstrip("/") + "/chat/completions"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
    }
    if provider == "openai":
        url = base_url.rstrip("/") + "/responses"
        body = {"model":model,"instructions":system_prompt,"input":user_prompt,
                "max_output_tokens":max(max_tokens,4096),"store":False,
                "text":{"format":{"type":"json_object"}}}
        if reasoning_effort != "auto":
            body["reasoning"]={"effort":reasoning_effort}
        resp = http_request_json(url,headers,body,timeout=timeout)
        text = "".join(b["text"] for x in resp.get("output",[]) if x.get("type")=="message"
                    for b in x.get("content",[]) if b.get("type")=="output_text")
        u=resp.get("usage") or {}; reason=(u.get("output_tokens_details") or {}).get("reasoning_tokens")
        return text, {"resolved_model":resp.get("model"),"system_fingerprint":resp.get("system_fingerprint"),
            "prompt_tokens":u.get("input_tokens"),"completion_tokens":u.get("output_tokens"),
            "reasoning_tokens":reason,"total_tokens":u.get("total_tokens"),"has_reasoning_content":bool(reason),
            "finish":resp.get("status"),"effective_temperature":body.get("temperature")}
    if provider == "openrouter":
        headers["HTTP-Referer"] = "https://github.com/vult-onco-consensus-benchmark"
        headers["X-Title"] = "OncoConsensus Oncology Consensus AI Benchmark"

    payload: dict = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }

    # Apply max_tokens / max_completion_tokens (auto-expand for thinking mode so JSON is never truncated)
    eff_max_tokens = max(max_tokens, 8192) if thinking == "on" else max_tokens
    if provider == "openai" and any(k in model.lower() for k in ("gpt-6", "gpt-5", "o1", "o3", "o4")):
        payload["max_completion_tokens"] = eff_max_tokens
    else:
        payload["max_tokens"] = eff_max_tokens

    # Thinking / reasoning controls
    if provider == "deepseek":
        if thinking == "on":
            payload["thinking"] = {"type": "enabled"}
            # DeepSeek thinking mode ignores/disallows low temperature on some builds; omit or keep safe
        elif thinking == "off":
            payload["thinking"] = {"type": "disabled"}
            payload["temperature"] = temperature
            payload["response_format"] = {"type": "json_object"}
        else:
            payload["temperature"] = temperature
            payload["response_format"] = {"type": "json_object"}
    else:
        if reasoning_effort and reasoning_effort != "auto":
            payload["reasoning_effort"] = reasoning_effort
        if provider == "openrouter" and thinking in ("on", "off"):
            payload["reasoning"] = {"enabled": (thinking == "on")}
        payload["temperature"] = temperature
        payload["response_format"] = {"type": "json_object"}

    # Auto-fallback if a reasoning model rejects temperature or response_format with HTTP 400
    try:
        resp = http_request_json(url, headers, payload, timeout=timeout)
    except urllib.error.HTTPError as e:
        if e.code == 400:
            err_body = e.read().decode("utf-8", errors="ignore")
            retried = False
            if "temperature" in err_body.lower() and "temperature" in payload:
                payload.pop("temperature", None)
                retried = True
            if "response_format" in err_body.lower() and "response_format" in payload:
                payload.pop("response_format", None)
                retried = True
            if "max_tokens" in err_body.lower() and "max_tokens" in payload:
                payload["max_completion_tokens"] = payload.pop("max_tokens")
                retried = True
            if retried:
                resp = http_request_json(url, headers, payload, timeout=timeout)
            else:
                raise urllib.error.HTTPError(e.url, e.code, f"{e.msg} | {err_body[:300]}", e.headers, None)
        else:
            raise

    msg = resp["choices"][0]["message"]
    content = msg.get("content") or ""
    usage = resp.get("usage") or {}
    comp_details = usage.get("completion_tokens_details") or {}
    meta = {
        "resolved_model": resp.get("model", model),
        "system_fingerprint": resp.get("system_fingerprint"),
        "prompt_tokens": usage.get("prompt_tokens"),
        "completion_tokens": usage.get("completion_tokens"),
        "reasoning_tokens": comp_details.get("reasoning_tokens") or usage.get("reasoning_tokens"),
        "total_tokens": usage.get("total_tokens"),
        "effective_temperature":payload.get("temperature"), "finish":resp["choices"][0].get("finish_reason"),
        "has_reasoning_content": bool(msg.get("reasoning_content") or msg.get("reasoning")),
    }
    return content, meta


def call_anthropic(
    model: str,
    system_prompt: str,
    user_prompt: str,
    temperature: float,
    max_tokens: int,
    base_url: str,
    api_key: str,
    thinking: str,
    timeout: int,
) -> Tuple[str, dict]:
    url = base_url.rstrip("/") + "/messages"
    headers = {
        "Content-Type": "application/json",
        "x-api-key": api_key,
        "anthropic-version": "2023-06-01",
    }
    payload: dict = {
        "model": model,
        "max_tokens": max(max_tokens, 4096),
        "system": system_prompt,
        "messages": [{"role": "user", "content": user_prompt}],
    }
    if thinking == "on":
        payload["thinking"] = {"type": "enabled", "budget_tokens": 2048}
        # Anthropic requires temperature=1 (or omitted) when thinking is enabled
    elif not model.startswith(("claude-opus-5-6","claude-sonnet-5-6")):
        payload["temperature"] = temperature

    resp = http_request_json(url, headers, payload, timeout=timeout)
    text_parts = [b.get("text", "") for b in resp.get("content", []) if b.get("type") == "text"]
    has_think = any(b.get("type") == "thinking" for b in resp.get("content", []))
    usage = resp.get("usage") or {}
    in_tok = usage.get("input_tokens")
    out_tok = usage.get("output_tokens")
    meta = {
        "resolved_model": resp.get("model", model),
        "system_fingerprint": None,
        "prompt_tokens": in_tok,
        "completion_tokens": out_tok,
        "reasoning_tokens": None,
        "total_tokens": (in_tok + out_tok) if (in_tok is not None and out_tok is not None) else None,
        "has_reasoning_content": has_think, "effective_temperature":payload.get("temperature"), "finish":resp.get("stop_reason"),
    }
    return "".join(text_parts), meta


def call_gemini(
    model: str,
    system_prompt: str,
    user_prompt: str,
    temperature: float,
    max_tokens: int,
    base_url: str,
    api_key: str,
    thinking: str,
    timeout: int,
) -> Tuple[str, dict]:
    clean_model = model.replace("models/", "")
    url = f"{base_url.rstrip('/')}/models/{clean_model}:generateContent"
    headers = {"x-goog-api-key":api_key,"Content-Type": "application/json"}
    gen_cfg: dict = {
        "temperature": temperature,
        "maxOutputTokens": max(max_tokens, 8192) if clean_model=="gemini-4-neon" else max_tokens,
        "responseMimeType": "application/json",
    }
    if thinking == "off":
        gen_cfg["thinkingConfig"] = {"thinkingBudget": 0}
    elif thinking == "on":
        gen_cfg["thinkingConfig"] = {"thinkingBudget": 2048}

    payload = {
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
        "generationConfig": gen_cfg,
    }
    try:
        resp = http_request_json(url, headers, payload, timeout=timeout)
    except urllib.error.HTTPError as e:
        if e.code == 400 and "thinkingConfig" in payload["generationConfig"]:
            payload["generationConfig"].pop("thinkingConfig", None)
            resp = http_request_json(url, headers, payload, timeout=timeout)
        else:
            raise

    parts = resp["candidates"][0]["content"].get("parts", [])
    text_parts = [p.get("text", "") for p in parts if not p.get("thought") and "text" in p]
    if not text_parts:
        text_parts = [p.get("text", "") for p in parts if "text" in p]
    usage = resp.get("usageMetadata") or {}
    meta = {
        "resolved_model": resp.get("modelVersion", clean_model),
        "system_fingerprint": None,
        "prompt_tokens": usage.get("promptTokenCount"),
        "completion_tokens": usage.get("candidatesTokenCount"),
        "reasoning_tokens": usage.get("thoughtsTokenCount"),
        "total_tokens": usage.get("totalTokenCount"),
        "has_reasoning_content": bool(usage.get("thoughtsTokenCount")), "effective_temperature":gen_cfg.get("temperature"),"finish":resp["candidates"][0].get("finishReason"),
    }
    return "".join(text_parts), meta


def call_mock_model(card: dict, profile: str, rng: random.Random) -> Tuple[str, dict]:
    gt = card["ground_truth_human"]
    letters = [o["letter"] for o in card["options"]]
    human_probs = [gt["human_prob_by_letter"][lt] for lt in letters]
    k = len(letters)

    if profile == "mock-calibrated":
        noisy = [max(0.01, p + rng.gauss(0, 0.07)) for p in human_probs]
        s = sum(noisy)
        probs = [v / s for v in noisy]
        sel_idx = max(range(k), key=lambda i: probs[i] + rng.gauss(0, 0.04))
        conf = round(max(30.0, min(98.0, probs[sel_idx] * 100.0 + rng.gauss(0, 4.0))), 1)
    elif profile == "mock-overconfident":
        sharp = [max(0.005, p + rng.gauss(0, 0.08)) ** 2.6 for p in human_probs]
        s = sum(sharp)
        probs = [v / s for v in sharp]
        sel_idx = max(range(k), key=lambda i: probs[i])
        conf = round(max(82.0, min(99.0, 91.0 + rng.gauss(0, 4.0))), 1)
    else:
        mixed = [0.45 * p + 0.55 * (1.0 / k) + max(0.0, rng.gauss(0, 0.12)) for p in human_probs]
        s = sum(mixed)
        probs = [v / s for v in mixed]
        sel_idx = rng.choices(range(k), weights=probs, k=1)[0]
        conf = round(max(55.0, min(95.0, 78.0 + rng.gauss(0, 8.0))), 1)

    prob_dict = {letters[i]: round(probs[i] * 100.0, 1) for i in range(k)}
    txt = json.dumps(
        {
            "selected_option": letters[sel_idx],
            "confidence_pct": conf,
            "option_probabilities": prob_dict,
            "clinical_rationale": f"[MOCK:{profile}] Simulated clinical choice for concurrent pipeline validation.",
        }
    )
    meta = {
        "resolved_model": profile,
        "system_fingerprint": "mock-v2",
        "prompt_tokens": 350,
        "completion_tokens": 140,
        "reasoning_tokens": 0,
        "total_tokens": 490,
        "has_reasoning_content": False,
    }
    return txt, meta


def invoke_once(
    args,
    api_key: str,
    base_url: str,
    card: dict,
    system_prompt: str,
    user_prompt: str,
    rng: random.Random,
) -> Tuple[Optional[dict], str, dict, Optional[str], float]:
    valid_letters = [o["letter"] for o in card["options"]]
    last_err = None
    raw_text = ""
    meta: dict = {}

    for attempt in range(1, args.max_retries + 1):
        t0 = time.monotonic()
        try:
            if args.provider == "mock":
                raw_text, meta = call_mock_model(card, args.model, rng)
            elif args.provider in ("openai", "deepseek", "openrouter"):
                raw_text, meta = call_openai_compatible(
                    args.model, system_prompt, user_prompt, args.temperature, args.max_tokens,
                    base_url, api_key, args.provider, args.thinking, args.reasoning_effort, args.timeout
                )
            elif args.provider == "anthropic":
                raw_text, meta = call_anthropic(
                    args.model, system_prompt, user_prompt, args.temperature, args.max_tokens,
                    base_url, api_key, args.thinking, args.timeout
                )
            elif args.provider == "gemini":
                raw_text, meta = call_gemini(
                    args.model, system_prompt, user_prompt, args.temperature, args.max_tokens,
                    base_url, api_key, args.thinking, args.timeout
                )
            else:
                raise ValueError(f"Unsupported provider: {args.provider}")

            latency = round(time.monotonic() - t0, 3)
            parsed, parse_err = parse_json_response(raw_text, valid_letters)
            if parsed is not None:
                return parsed, raw_text, meta, None, latency
            last_err = parse_err
        except urllib.error.HTTPError as e:
            body = ""
            try:
                body = e.read().decode("utf-8", errors="ignore")[:300]
            except Exception:
                pass
            last_err = f"HTTP {e.code}: {body or e.reason}"
            # Extra backoff on HTTP 429 rate-limit or 503 overload
            if e.code in (429, 503, 529) and attempt < args.max_retries:
                backoff = min(30.0, (2.2 ** attempt) + rng.uniform(0.5, 2.5))
                time.sleep(backoff)
                continue
        except Exception as e:
            last_err = str(e)

        if attempt < args.max_retries:
            time.sleep(min(15.0, (1.8 ** attempt) + rng.uniform(0.2, 1.0)))

    return None, raw_text, meta, last_err, 0.0


def evaluate_card_worker(
    idx: int,
    card: dict,
    args,
    api_key: str,
    base_url: str,
) -> dict:
    # Deterministic per-question RNG for thread safety & full reproducibility
    rng = random.Random(args.seed * 1000003 + idx)
    uid = card["uid"]
    system_prompt = get_system_prompt(card)
    user_prompt = build_user_prompt(card)
    valid_letters = [o["letter"] for o in card["options"]]

    samples = []
    sample_errors = []
    metas = []
    latencies = []

    n_runs = args.n_samples if args.mode == "panel" else 1
    for s_idx in range(n_runs):
        if STOP.is_set():return None
        parsed, raw_text, meta, err, lat = invoke_once(args, api_key, base_url, card, system_prompt, user_prompt, rng)
        record_usage(args,uid,meta,err,raw_text,valid_letters)
        if parsed is not None:
            samples.append(parsed)
            metas.append(meta)
            latencies.append(lat)
        else:
            sample_errors.append({"sample": s_idx, "error": err, "raw": raw_text[:300]})
        if args.sleep > 0 and args.provider != "mock":
            time.sleep(args.sleep)

    model_label = args.model_tag or args.model
    ts_utc = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    if not samples:
        return {
            "uid": uid,
            "model": model_label,
            "requested_model": args.model,
            "provider": args.provider,
            "mode": args.mode,
            "thinking": args.thinking,
            "status": "FAILED",
            "timestamp_utc": ts_utc,
            "errors": sample_errors, "usage":meta, "raw_response":raw_text,
        }

    vote_counts = {lt: 0 for lt in valid_letters}
    for s in samples:
        vote_counts[s["selected_option"]] += 1

    if args.mode == "panel":
        emp_dist = {lt: round(vote_counts[lt] / len(samples), 6) for lt in valid_letters}
        avg_self_dist = {
            lt: round(sum(s["option_probs"].get(lt, 0.0) for s in samples) / len(samples), 6)
            for lt in valid_letters
        }
        final_dist = emp_dist
        primary_choice = max(valid_letters, key=lambda lt: (vote_counts[lt], avg_self_dist[lt]))
    else:
        final_dist = samples[0]["option_probs"]
        avg_self_dist = final_dist
        primary_choice = samples[0]["selected_option"]

    confs = [s["confidence_pct"] for s in samples if s["confidence_pct"] is not None]
    mean_conf = round(sum(confs) / len(confs), 2) if confs else None

    def sum_meta(k: str) -> Optional[int]:
        vals = [m.get(k) for m in metas if m.get(k) is not None]
        return sum(vals) if vals else None

    resolved_models = sorted({m.get("resolved_model") for m in metas if m.get("resolved_model")})
    fingerprints = sorted({m.get("system_fingerprint") for m in metas if m.get("system_fingerprint")})

    return {
        "uid": uid,
        "year": card["year"],
        "edition": card["edition"],
        "evaluation_split": card["evaluation_split"],
        "cancer_type": card.get("cancer_type", "Prostate Cancer"),
        "model": model_label,
        "requested_model": args.model,
        "resolved_model": resolved_models[0] if len(resolved_models) == 1 else resolved_models,
        "system_fingerprint": fingerprints[0] if len(fingerprints) == 1 else (fingerprints or None),
        "provider": args.provider,
        "mode": args.mode,
        "thinking": args.thinking,
        "reasoning_effort": args.reasoning_effort,
        "temperature_requested": args.temperature,
        "temperature": None if args.provider in ("anthropic","openai") or args.thinking=="on" else args.temperature,
        "n_samples_ok": len(samples),
        "raw_response": raw_text, "transport_meta":meta,
        "status": "OK",
        "selected_option": primary_choice,
        "confidence_pct": mean_conf,
        "ai_prob_by_letter": final_dist,
        "ai_self_reported_prob_by_letter": avg_self_dist,
        "panel_vote_counts": vote_counts,
        "clinical_rationale": samples[0]["clinical_rationale"],
        "usage": {
            "prompt_tokens": sum_meta("prompt_tokens"),
            "completion_tokens": sum_meta("completion_tokens"),
            "reasoning_tokens": sum_meta("reasoning_tokens"),
            "total_tokens": sum_meta("total_tokens"),
        },
        "latency_sec": round(sum(latencies) / len(latencies), 3) if latencies else None,
        "timestamp_utc": ts_utc,
        "errors": sample_errors,
    }


def main():
    parser = argparse.ArgumentParser(description="Run concurrent multi-model oncology consensus evaluation (v2.0).")
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET, help="Path to eval cards JSONL")
    parser.add_argument(
        "--provider",
        choices=["openai", "anthropic", "gemini", "deepseek", "openrouter", "mock"],
        required=True,
    )
    parser.add_argument("--model", default="", help="Exact API Model ID (or mock-calibrated / mock-overconfident / mock-baseline)")
    parser.add_argument("--model-tag", default="", help="Custom display/output label (e.g. deepseek-v4-pro_thinking-on)")
    parser.add_argument("--base-url", default="", help="Optional override API base URL")
    parser.add_argument("--mode", choices=["single", "panel"], default="single")
    parser.add_argument("--n-samples", type=int, default=1, help="Samples per question in panel mode (default 10)")
    parser.add_argument("--workers", type=int, default=8, help="Concurrent worker threads (default: 8)")
    parser.add_argument("--temperature", type=float, default=0.0)
    parser.add_argument("--max-tokens", type=int, default=1024)
    parser.add_argument("--thinking", choices=["auto", "on", "off"], default="auto", help="Thinking mode toggle (DeepSeek/Claude/Gemini/OpenRouter)")
    parser.add_argument("--reasoning-effort", choices=["auto", "low", "medium", "high"], default="auto", help="Reasoning effort for OpenAI reasoning models")
    parser.add_argument("--timeout", type=int, default=120, help="HTTP timeout per request (sec)")
    parser.add_argument("--limit", type=int, default=0, help="Limit number of questions for quick test (0 = all)")
    parser.add_argument("--max-retries", type=int, default=1)
    parser.add_argument("--sleep", type=float, default=0.0, help="Optional delay (sec) between samples")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--resume", action="store_true", help="Resume from existing output file (retries FAILED items)")
    parser.add_argument("--list-models", action="store_true", help="List available Model IDs for --provider and exit")
    parser.add_argument("--model-filter", default="", help="Optional substring filter for --list-models")
    args = parser.parse_args()
    if args.model in STUDY_MODELS:args.max_tokens=output_cap(args.model,args.thinking)
    if args.resume and os.getenv('ONCO_RETRY_TRUNCATED')=='1' and (args.model=='gemini-4-neon' or (args.model=='deepseek-v4-pro' and args.thinking=='on')):
        args.max_tokens=24576
        args.timeout=600
        if os.getenv('ONCO_RETRY_LAST_NINE')=='1':
            args.max_tokens=49152 if args.model=='gemini-4-neon' else 32768
            args.timeout=1000

    if args.list_models:
        list_provider_models(args)
        return

    if not args.model:
        parser.error("--model is required unless --list-models is set")

    api_key, base_url = resolve_api_key_and_url(args)
    if args.provider != "mock" and not api_key:
        raise SystemExit(
            f"ERROR: Missing API key environment variable for provider={args.provider}. "
            f"Set OPENAI_API_KEY / ANTHROPIC_API_KEY / GEMINI_API_KEY / DEEPSEEK_API_KEY / OPENROUTER_API_KEY."
        )

    if args.mode == "panel" and args.n_samples < 2:
        args.n_samples = 10
        if args.temperature == 0.0:
            args.temperature = 0.7

    model_label = args.model_tag or args.model
    safe_model = re.sub(r"[^A-Za-z0-9._-]+", "_", model_label)
    ds_tag = args.dataset.stem
    out_path = args.output or (RESULTS_DIR / f"eval_{safe_model}_{args.mode}_{ds_tag}.jsonl")
    out_path.parent.mkdir(parents=True, exist_ok=True)

    with open(args.dataset, encoding="utf-8") as f:
        cards = [json.loads(line) for line in f if line.strip()]
    if args.limit > 0:
        cards = cards[: args.limit]

    # On --resume, keep only previously OK records (automatically retry any FAILED items!)
    done_uids = set()
    if args.resume and out_path.exists():
        kept_lines = []
        failed_prev = 0
        with open(out_path, encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                obj = json.loads(line)
                if obj.get("status") == "OK":
                    done_uids.add(obj["uid"])
                    kept_lines.append(line)
                else:
                    failed_prev += 1
        if failed_prev > 0:
            with open(out_path, "w", encoding="utf-8") as f:
                f.writelines(kept_lines)
        print(f"Resuming {out_path.name}: {len(done_uids)} OK skipped, {failed_prev} prior FAILED will be retried.")
        mode_open = "a"
    else:
        mode_open = "w"

    todo = [(i, c) for i, c in enumerate(cards) if c["uid"] not in done_uids]
    workers = max(1, min(args.workers, len(todo) or 1))
    print(
        f"Starting OncoConsensus eval v2.0 | tag={model_label} | model={args.model} | provider={args.provider} "
        f"| mode={args.mode} (M={args.n_samples}) | thinking={args.thinking} | workers={workers} | todo={len(todo)}"
    )

    if not todo:
        print(f"All {len(cards)} questions already completed in {out_path}!")
        return

    t_start = time.monotonic()
    write_lock = threading.Lock()
    completed = 0
    failed = 0
    tot_prompt = 0
    tot_comp = 0
    tot_reason = 0
    resolved_set = set()

    with open(out_path, mode_open, encoding="utf-8") as fout:
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
            future_map = {
                ex.submit(evaluate_card_worker, idx, card, args, api_key, base_url): card["uid"]
                for idx, card in todo
            }
            for fut in concurrent.futures.as_completed(future_map):
                rec = fut.result()
                if rec is None:continue
                with write_lock:
                    fout.write(json.dumps(rec, ensure_ascii=False) + "\n")
                    fout.flush()
                    if rec.get("status") == "OK":
                        completed += 1
                        rm = rec.get("resolved_model")
                        if isinstance(rm, list):
                            resolved_set.update(rm)
                        elif rm:
                            resolved_set.add(rm)
                        u = rec.get("usage") or {}
                        tot_prompt += u.get("prompt_tokens") or 0
                        tot_comp += u.get("completion_tokens") or 0
                        tot_reason += u.get("reasoning_tokens") or 0
                    else:
                        failed += 1
                    done_now = completed + failed
                    if done_now>=8 and failed>=0.4*done_now:STOP.set()
                    if done_now in (1,8) or done_now % max(1, min(25, len(todo) // 5 or 1)) == 0 or done_now == len(todo):
                        elapsed = time.monotonic() - t_start
                        rate = done_now / elapsed if elapsed > 0 else 0
                        eta = (len(todo) - done_now) / rate if rate > 0 else 0
                        print(
                            f"  [{done_now}/{len(todo)}] OK={completed} Failed={failed} | "
                            f"{rate:.1f} q/s | elapsed={elapsed:.1f}s | ETA={eta:.1f}s"
                        )

    if STOP.is_set():raise SystemExit("Paused: check audit/attempts.jsonl for credentials, model access or rate limit.")
    elapsed_total = round(time.monotonic() - t_start, 2)
    prov = {
        "model_tag": model_label,
        "requested_model": args.model,
        "resolved_models_observed": sorted(resolved_set),
        "provider": args.provider,
        "base_url": base_url or "mock",
        "dataset": "datasets/" + args.dataset.name, "max_output_tokens":args.max_tokens,
        "mode": args.mode,
        "n_samples": args.n_samples,
        "workers": workers,
        "temperature_requested": args.temperature,
        "temperature": None if args.provider in ("anthropic","openai") or args.thinking=="on" else args.temperature,
        "thinking": args.thinking,
        "reasoning_effort": args.reasoning_effort,
        "run_completed_ok": completed,
        "run_failed": failed,
        "prior_ok_resumed": len(done_uids),
        "total_tokens_this_run": {
            "prompt_tokens": tot_prompt,
            "completion_tokens": tot_comp,
            "reasoning_tokens": tot_reason,
            "total_tokens": tot_prompt + tot_comp + (tot_reason if args.provider=="gemini" else 0),
        },
        "elapsed_sec": elapsed_total,
        "finished_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "output_jsonl": os.path.relpath(out_path, BASE_DIR),
    }
    prov_path = out_path.with_suffix(".provenance.json")
    prov_path.write_text(json.dumps(prov, indent=2, ensure_ascii=False), encoding="utf-8")

    print(
        f"Finished in {elapsed_total}s! OK={completed}, Failed={failed} | "
        f"Tokens(in={tot_prompt:,}, out={tot_comp:,}, reason={tot_reason:,}) | "
        f"Resolved={sorted(resolved_set)} | Saved -> {out_path}"
    )


if __name__ == "__main__":
    main()