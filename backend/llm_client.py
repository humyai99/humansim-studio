"""Local LLM Connector supporting Ollama, LM Studio, and OpenAI-compatible Intranet endpoints."""

from __future__ import annotations

from typing import Any

import httpx


async def scan_local_providers() -> dict[str, Any]:
    """Probe localhost Ollama (11434) and LM Studio (1234) to discover installed local models."""
    found: dict[str, Any] = {
        "ollama": {"reachable": False, "base_url": "http://127.0.0.1:11434", "models": []},
        "lmstudio": {"reachable": False, "base_url": "http://127.0.0.1:1234", "models": []},
    }

    async with httpx.AsyncClient(timeout=2.0) as client:
        # Check Ollama
        try:
            resp = await client.get("http://127.0.0.1:11434/api/tags")
            if resp.status_code == 200:
                data = resp.json()
                models = [m.get("name") for m in data.get("models", []) if m.get("name")]
                found["ollama"]["reachable"] = True
                found["ollama"]["models"] = models
        except Exception:
            pass

        # Check LM Studio
        try:
            resp = await client.get("http://127.0.0.1:1234/v1/models")
            if resp.status_code == 200:
                data = resp.json()
                models = [m.get("id") for m in data.get("data", []) if m.get("id")]
                found["lmstudio"]["reachable"] = True
                found["lmstudio"]["models"] = models
        except Exception:
            pass

    return found


def _normalize_openai_base(base_url: str) -> str:
    """Normalize any OpenAI-compatible base URL (with or without /v1 or /chat/completions)."""
    url = (base_url or "").strip().rstrip("/")
    for suffix in ("/chat/completions", "/models"):
        if url.endswith(suffix):
            url = url[: -len(suffix)].rstrip("/")
    if not url:
        return ""
    if url.endswith("/v1") or "/v1/" in url or url.endswith("/openai"):
        return url
    return f"{url}/v1"


async def test_llm_connection(settings: dict[str, Any]) -> dict[str, Any]:
    """Verify connectivity to the configured LLM provider (Ollama, LM Studio, or OpenAI-compatible)."""
    provider = settings.get("llm_provider", "offline")
    if provider == "offline":
        return {
            "ok": True,
            "provider": "offline",
            "message": "โหมดจำลองในตัว (Offline Engine) พร้อมใช้งานทันทีโดยไม่ต้องเชื่อมต่อเซิร์ฟเวอร์ภายนอก",
        }

    raw_base = (settings.get("llm_base_url") or "").strip().rstrip("/")
    model = (settings.get("llm_model") or "").strip()
    api_key = (settings.get("llm_api_key") or "").strip()

    if not raw_base:
        return {"ok": False, "provider": provider, "message": "กรุณาระบุ Base URL ของเซิร์ฟเวอร์ LLM"}

    try:
        async with httpx.AsyncClient(timeout=12.0) as client:
            if provider == "ollama":
                resp = await client.get(f"{raw_base}/api/tags")
                resp.raise_for_status()
                models = [m.get("name") for m in resp.json().get("models", []) if m.get("name")]
                if model and model not in models and models:
                    return {
                        "ok": True,
                        "provider": provider,
                        "models": models,
                        "message": f"เชื่อมต่อ Ollama สำเร็จ (พบ {len(models)} โมเดล แต่ยังไม่มี '{model}' — เลือกจากรายการที่พบได้)",
                    }
                return {
                    "ok": True,
                    "provider": provider,
                    "models": models,
                    "message": f"เชื่อมต่อ Ollama สำเร็จ พร้อมใช้งานโมเดล ({len(models)} โมเดลในเครื่อง)",
                }

            # LM Studio or OpenAI-Compatible endpoint
            api_base = _normalize_openai_base(raw_base)
            headers = {"Content-Type": "application/json"}
            if api_key:
                headers["Authorization"] = f"Bearer {api_key}"

            # 1) Try GET /models first
            models: list[str] = []
            models_resp = await client.get(f"{api_base}/models", headers=headers)
            if models_resp.status_code == 200:
                payload = models_resp.json()
                data_list = payload.get("data", []) if isinstance(payload, dict) else []
                models = [m.get("id") for m in data_list if isinstance(m, dict) and m.get("id")]
                if not model or (models and model in models):
                    return {
                        "ok": True,
                        "provider": provider,
                        "models": models[:30],
                        "message": f"เชื่อมต่อ OpenAI-Compatible สำเร็จ (พบ {len(models)} โมเดลที่พร้อมใช้งาน)",
                    }
                if models:
                    return {
                        "ok": True,
                        "provider": provider,
                        "models": models[:30],
                        "message": f"เชื่อมต่อสำเร็จ (พบ {len(models)} โมเดล) — ตรวจชื่อโมเดล '{model}' หรือคลิกเลือกจากรายการด้านล่าง",
                    }

            if models_resp.status_code in (401, 403):
                return {
                    "ok": False,
                    "provider": provider,
                    "message": f"ยืนยันตัวตนไม่ผ่าน (HTTP {models_resp.status_code}): กรุณาตรวจสอบ API Key ของ OpenAI-Compatible",
                }

            # 2) Fallback ping via POST /chat/completions (for gateways that disable /models)
            if not model:
                return {
                    "ok": False,
                    "provider": provider,
                    "message": f"Endpoint /models ตอบกลับ HTTP {models_resp.status_code} กรุณาระบุชื่อ Model เพื่อทดสอบผ่าน /chat/completions",
                }
            ping_resp = await client.post(
                f"{api_base}/chat/completions",
                headers=headers,
                json={
                    "model": model,
                    "max_tokens": 8,
                    "temperature": 0,
                    "messages": [{"role": "user", "content": "ตอบว่า OK"}],
                },
            )
            if ping_resp.status_code == 200:
                return {
                    "ok": True,
                    "provider": provider,
                    "models": [model],
                    "message": f"เชื่อมต่อ OpenAI-Compatible และทดสอบเรียกโมเดล '{model}' สำเร็จ!",
                }
            err_snippet = ping_resp.text[:160].replace("\n", " ")
            return {
                "ok": False,
                "provider": provider,
                "message": f"เรียกโมเดล '{model}' ไม่สำเร็จ (HTTP {ping_resp.status_code}): {err_snippet}",
            }
    except Exception as exc:
        return {
            "ok": False,
            "provider": provider,
            "message": f"เชื่อมต่อไม่สำเร็จ ({exc.__class__.__name__}): กรุณาตรวจสอบ Base URL / การเชื่อมต่อเครือข่าย หรือเปิดใช้ Offline Engine ชั่วคราว",
        }


async def chat_completion(
    settings: dict[str, Any],
    system_prompt: str,
    user_prompt: str,
    max_tokens: int = 450,
) -> str | None:
    """Send a chat completion request to local Ollama / LM Studio / OpenAI-compatible server.

    Returns None when provider is 'offline' or if the server is unavailable so callers
    can gracefully fall back to the built-in Thai cognitive simulator.
    """
    provider = settings.get("llm_provider", "offline")
    if provider == "offline":
        return None

    raw_base = (settings.get("llm_base_url") or "").strip().rstrip("/")
    model = (settings.get("llm_model") or "").strip()
    api_key = (settings.get("llm_api_key") or "").strip()
    temperature = float(settings.get("temperature", 0.6))

    if not raw_base or not model:
        return None

    try:
        async with httpx.AsyncClient(timeout=35.0) as client:
            if provider == "ollama":
                payload = {
                    "model": model,
                    "stream": False,
                    "options": {"temperature": temperature, "num_predict": max_tokens},
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                }
                resp = await client.post(f"{raw_base}/api/chat", json=payload)
                resp.raise_for_status()
                content = resp.json().get("message", {}).get("content", "").strip()
                return content or None

            api_base = _normalize_openai_base(raw_base)
            headers = {"Content-Type": "application/json"}
            if api_key:
                headers["Authorization"] = f"Bearer {api_key}"
            payload = {
                "model": model,
                "temperature": temperature,
                "max_tokens": max_tokens,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            }
            resp = await client.post(f"{api_base}/chat/completions", headers=headers, json=payload)
            resp.raise_for_status()
            choices = resp.json().get("choices", [])
            if choices:
                content = choices[0].get("message", {}).get("content", "").strip()
                return content or None
            return None
    except Exception:
        return None
