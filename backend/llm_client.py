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


async def test_llm_connection(settings: dict[str, Any]) -> dict[str, Any]:
    """Verify connectivity to the configured LLM provider."""
    provider = settings.get("llm_provider", "offline")
    if provider == "offline":
        return {
            "ok": True,
            "provider": "offline",
            "message": "โหมดจำลองในตัว (Offline Engine) พร้อมใช้งานทันทีโดยไม่ต้องเปิด Ollama",
        }

    base_url = (settings.get("llm_base_url") or "").rstrip("/")
    model = settings.get("llm_model") or ""
    api_key = settings.get("llm_api_key") or ""

    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            if provider == "ollama":
                resp = await client.get(f"{base_url}/api/tags")
                resp.raise_for_status()
                models = [m.get("name") for m in resp.json().get("models", []) if m.get("name")]
                if model and model not in models and models:
                    return {
                        "ok": True,
                        "provider": provider,
                        "models": models,
                        "message": f"เชื่อมต่อ Ollama สำเร็จ (พบ {len(models)} โมเดล แต่ยังไม่มี '{model}' — แนะนำเลือกจากรายการที่พบ)",
                    }
                return {
                    "ok": True,
                    "provider": provider,
                    "models": models,
                    "message": f"เชื่อมต่อ Ollama สำเร็จ พร้อมใช้งานโมเดล ({len(models)} โมเดลในเครื่อง)",
                }
            else:
                headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
                url = f"{base_url}/models" if base_url.endswith("/v1") else f"{base_url}/v1/models"
                resp = await client.get(url, headers=headers)
                resp.raise_for_status()
                models = [m.get("id") for m in resp.json().get("data", []) if m.get("id")]
                return {
                    "ok": True,
                    "provider": provider,
                    "models": models,
                    "message": f"เชื่อมต่อ {provider} สำเร็จ (พบ {len(models)} โมเดล)",
                }
    except Exception as exc:
        return {
            "ok": False,
            "provider": provider,
            "message": f"เชื่อมต่อไม่สำเร็จ ({exc.__class__.__name__}): กรุณาตรวจสอบว่าเปิดโปรแกรม Ollama / LM Studio แล้ว หรือสลับใช้โหมด Offline Engine",
        }


async def chat_completion(
    settings: dict[str, Any],
    system_prompt: str,
    user_prompt: str,
    max_tokens: int = 450,
) -> str | None:
    """Send a chat completion request to local Ollama / LM Studio / OpenAI-compatible server.

    Returns None when provider is 'offline' or if the local server is unavailable so callers
    can gracefully fall back to the built-in Thai cognitive simulator.
    """
    provider = settings.get("llm_provider", "offline")
    if provider == "offline":
        return None

    base_url = (settings.get("llm_base_url") or "").rstrip("/")
    model = settings.get("llm_model") or ""
    api_key = settings.get("llm_api_key") or ""
    temperature = float(settings.get("temperature", 0.6))

    if not base_url or not model:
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
                resp = await client.post(f"{base_url}/api/chat", json=payload)
                resp.raise_for_status()
                content = resp.json().get("message", {}).get("content", "").strip()
                return content or None
            else:
                headers = {"Content-Type": "application/json"}
                if api_key:
                    headers["Authorization"] = f"Bearer {api_key}"
                url = (
                    f"{base_url}/chat/completions"
                    if base_url.endswith("/v1")
                    else f"{base_url}/v1/chat/completions"
                )
                payload = {
                    "model": model,
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                }
                resp = await client.post(url, headers=headers, json=payload)
                resp.raise_for_status()
                choices = resp.json().get("choices", [])
                if choices:
                    content = choices[0].get("message", {}).get("content", "").strip()
                    return content or None
                return None
    except Exception:
        return None
