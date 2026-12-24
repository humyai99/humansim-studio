"""HumanSim Studio Local FastAPI Server (100% On-Device Privacy)."""

from __future__ import annotations

import json
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from backend import db
from backend.cognitive_engine import (
    clamp,
    format_dataset_record,
    generate_human_turn,
    run_cognitive_pipeline,
)
from backend.llm_client import scan_local_providers, test_llm_connection

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    db.init_db()
    yield


app = FastAPI(
    title="HumanSim Studio Local",
    description="100% On-Device Human-Behavior Simulation & AI Development Studio",
    version="1.0.0",
    lifespan=lifespan,
)


# -------------------- PYDANTIC SCHEMAS --------------------
class PersonaPayload(BaseModel):
    id: str | None = None
    name: str
    role: str
    hidden_goal: str
    style: str
    patience: int = Field(ge=0, le=100)
    tech: int = Field(ge=0, le=100)
    clarity: int = Field(ge=0, le=100)
    indecision: int = Field(ge=0, le=100)
    error_rate: int = Field(ge=0, le=100)


class ScenarioPayload(BaseModel):
    id: str | None = None
    title: str
    domain: str
    category_key: str = "urgent_refund"
    description: str
    opening: str
    sop_rules: list[str]
    form_sample: dict[str, Any] | None = None


class SimulationStepRequest(BaseModel):
    persona_id: str
    scenario_id: str
    ai_mode: str = "ab"  # ab | cognitive | scripted
    turn_index: int = 0
    emotion: dict[str, int] = Field(default_factory=lambda: {"frustration": 35, "trust": 45, "hesitation": 40})
    history: list[dict[str, Any]] = Field(default_factory=list)
    inject_type: str | None = None
    custom_text: str | None = None
    cog_config: dict[str, Any] | None = None


class CognitiveInspectRequest(BaseModel):
    persona_id: str
    scenario_id: str
    turn_index: int = 0
    human_turn: dict[str, Any]
    emotion: dict[str, int] = Field(default_factory=lambda: {"frustration": 35, "trust": 45, "hesitation": 40})
    cog_config: dict[str, Any]


class DatasetCreatePayload(BaseModel):
    record_type: str = "dpo"
    approved: bool = True
    score: int = 85
    persona_name: str
    scenario_title: str
    prompt: str
    chosen: str
    rejected: str
    critique: str = ""
    workflow_trace: dict[str, Any] | None = None


class DatasetApprovePayload(BaseModel):
    approved: bool


class SettingsPayload(BaseModel):
    llm_provider: str | None = None
    llm_base_url: str | None = None
    llm_model: str | None = None
    llm_api_key: str | None = None
    temperature: float | None = None
    cog_empathy: bool | None = None
    cog_memory: bool | None = None
    cog_clarify: bool | None = None
    cog_sop_flex: bool | None = None
    cog_verbosity: int | None = None


# -------------------- API ROUTES --------------------
@app.get("/api/health")
def api_health() -> dict[str, Any]:
    return {
        "status": "ok",
        "db_path": str(db.get_db_path()),
        "mode": "100% Local On-Device",
    }


@app.get("/api/bootstrap")
def api_bootstrap() -> dict[str, Any]:
    return {
        "settings": db.get_settings(),
        "personas": db.list_personas(),
        "scenarios": db.list_scenarios(),
        "datasets": db.list_datasets(0),
    }


# --- Settings & Local LLM ---
@app.get("/api/settings")
def api_get_settings() -> dict[str, Any]:
    return db.get_settings()


@app.put("/api/settings")
def api_update_settings(payload: SettingsPayload) -> dict[str, Any]:
    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    return db.update_settings(updates)


@app.get("/api/llm/scan")
async def api_scan_llm() -> dict[str, Any]:
    return await scan_local_providers()


@app.post("/api/llm/test")
async def api_test_llm(payload: SettingsPayload | None = None) -> dict[str, Any]:
    current = db.get_settings()
    if payload:
        for k, v in payload.model_dump().items():
            if v is not None:
                current[k] = v
    return await test_llm_connection(current)


# --- Personas ---
@app.get("/api/personas")
def api_list_personas() -> list[dict[str, Any]]:
    return db.list_personas()


@app.post("/api/personas")
def api_upsert_persona(payload: PersonaPayload) -> dict[str, Any]:
    data = payload.model_dump()
    if not data.get("id"):
        data["id"] = f"p-{int(time.time() * 1000)}"
    return db.upsert_persona(data)


# --- Scenarios ---
@app.get("/api/scenarios")
def api_list_scenarios() -> list[dict[str, Any]]:
    return db.list_scenarios()


@app.post("/api/scenarios")
def api_upsert_scenario(payload: ScenarioPayload) -> dict[str, Any]:
    data = payload.model_dump()
    if not data.get("id"):
        data["id"] = f"s-{int(time.time() * 1000)}"
    return db.upsert_scenario(data)


# --- Simulation & Cognitive Loop ---
@app.post("/api/simulate/step")
async def api_simulate_step(req: SimulationStepRequest) -> dict[str, Any]:
    persona = db.get_persona(req.persona_id)
    scenario = db.get_scenario(req.scenario_id)
    if not persona or not scenario:
        raise HTTPException(status_code=404, detail="Persona or Scenario not found")

    settings = db.get_settings()
    cog_cfg = req.cog_config or settings
    emotion = dict(req.emotion)

    # Apply pre-turn emotion shifts from injected edge cases
    if req.inject_type == "change_mind":
        emotion["hesitation"] = clamp(emotion.get("hesitation", 40) + 22, 0, 100)
    elif req.inject_type == "escalate":
        emotion["frustration"] = clamp(emotion.get("frustration", 35) + 24, 0, 100)
    elif req.inject_type == "typo_ambiguous":
        emotion["hesitation"] = clamp(emotion.get("hesitation", 40) + 15, 0, 100)
    elif req.inject_type == "policy_push":
        emotion["frustration"] = clamp(emotion.get("frustration", 35) + 12, 0, 100)

    human = await generate_human_turn(
        turn_index=req.turn_index,
        persona=persona,
        scenario=scenario,
        state_emotion=emotion,
        history=req.history,
        settings=settings,
        inject_type=req.inject_type,
        custom_text=req.custom_text,
    )

    cog_res = await run_cognitive_pipeline(
        human_turn=human,
        persona=persona,
        scenario=scenario,
        turn_idx=req.turn_index,
        state_emotion=emotion,
        cog_cfg=cog_cfg,
        settings=settings,
        history=req.history,
        mode="cognitive",
    )
    scr_res = await run_cognitive_pipeline(
        human_turn=human,
        persona=persona,
        scenario=scenario,
        turn_idx=req.turn_index,
        state_emotion=emotion,
        cog_cfg=cog_cfg,
        settings=settings,
        history=req.history,
        mode="scripted",
    )

    # Update affective state after AI responds
    after_state = dict(emotion)
    if req.ai_mode == "scripted":
        after_state["frustration"] = clamp(after_state.get("frustration", 35) + 14, 0, 100)
        after_state["trust"] = clamp(after_state.get("trust", 45) - 9, 0, 100)
        after_state["hesitation"] = clamp(after_state.get("hesitation", 40) + 8, 0, 100)
    else:
        sc = cog_res["scores"]
        after_state["frustration"] = clamp(after_state.get("frustration", 35) + (-11 if sc["empathy"] >= 75 else 7), 5, 100)
        after_state["trust"] = clamp(after_state.get("trust", 45) + (11 if sc["overall"] >= 78 else -4), 5, 100)
        after_state["hesitation"] = clamp(after_state.get("hesitation", 40) + (-10 if sc["ambiguity"] >= 75 else 5), 5, 100)

    return {
        "index": req.turn_index,
        "human": human,
        "cognitive": cog_res,
        "scripted": scr_res,
        "after_state": after_state,
    }


@app.post("/api/cognitive/inspect")
async def api_cognitive_inspect(req: CognitiveInspectRequest) -> dict[str, Any]:
    persona = db.get_persona(req.persona_id)
    scenario = db.get_scenario(req.scenario_id)
    if not persona or not scenario:
        raise HTTPException(status_code=404, detail="Persona or Scenario not found")

    settings = db.get_settings()
    return await run_cognitive_pipeline(
        human_turn=req.human_turn,
        persona=persona,
        scenario=scenario,
        turn_idx=req.turn_index,
        state_emotion=req.emotion,
        cog_cfg=req.cog_config,
        settings=settings,
        mode="cognitive",
    )


# --- Datasets ---
@app.get("/api/datasets")
def api_list_datasets(min_score: int = Query(default=0, ge=0, le=100)) -> list[dict[str, Any]]:
    return db.list_datasets(min_score)


@app.post("/api/datasets")
def api_create_dataset(payload: DatasetCreatePayload) -> dict[str, Any]:
    return db.insert_dataset(payload.model_dump())


@app.post("/api/datasets/generate-batch")
async def api_generate_dataset_batch() -> dict[str, Any]:
    personas = db.list_personas()
    scenarios = db.list_scenarios()
    settings = db.get_settings()
    injects = ["change_mind", "escalate", "typo_ambiguous", "policy_push"]
    created: list[dict[str, Any]] = []

    for i in range(4):
        p = personas[i % len(personas)]
        s = scenarios[(i + 1) % len(scenarios)]
        inj = injects[i]
        emotion = {"frustration": 48, "trust": 42, "hesitation": 55}
        human = await generate_human_turn(1, p, s, emotion, [], settings, inject_type=inj)
        cog = await run_cognitive_pipeline(human, p, s, 1, emotion, settings, settings, mode="cognitive")
        scr = await run_cognitive_pipeline(human, p, s, 1, emotion, settings, settings, mode="scripted")

        rec = db.insert_dataset(
            {
                "id": f"ds-batch-{int(time.time() * 1000)}-{i}",
                "record_type": "dpo",
                "approved": cog["scores"]["overall"] >= 75,
                "score": cog["scores"]["overall"],
                "persona_name": f"{p['name']} ({p['role']})",
                "scenario_title": s["title"],
                "prompt": human["text"],
                "chosen": cog["reply"],
                "rejected": scr["reply"],
                "critique": f"Batch Synthetic ({inj}): Delta +{cog['scores']['overall'] - scr['scores']['overall']} คะแนนความคล้ายคน ({cog['engine_used']})",
                "workflow_trace": None,
            }
        )
        created.append(rec)

    return {"created": created, "total": len(db.list_datasets(0))}


@app.patch("/api/datasets/{dataset_id}")
def api_approve_dataset(dataset_id: str, payload: DatasetApprovePayload) -> dict[str, Any]:
    rec = db.toggle_dataset_approved(dataset_id, payload.approved)
    if not rec:
        raise HTTPException(status_code=404, detail="Dataset record not found")
    return rec


@app.delete("/api/datasets/{dataset_id}")
def api_delete_dataset(dataset_id: str) -> dict[str, Any]:
    ok = db.delete_dataset(dataset_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Dataset record not found")
    return {"deleted": True, "id": dataset_id}


@app.get("/api/datasets/export")
def api_export_datasets(
    fmt: str = Query(default="dpo", pattern="^(dpo|sft|workflow)$"),
    min_score: int = Query(default=0, ge=0, le=100),
) -> PlainTextResponse:
    rows = [r for r in db.list_datasets(min_score) if r["approved"]]
    lines = [json.dumps(format_dataset_record(r, fmt), ensure_ascii=False) for r in rows]
    content = "\n".join(lines)
    return PlainTextResponse(
        content=content,
        media_type="application/x-ndjson; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="humansim_{fmt}_dataset.jsonl"'},
    )


# -------------------- STATIC FRONTEND (100% OFFLINE) --------------------
if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


@app.get("/")
def serve_index() -> FileResponse:
    return FileResponse(str(FRONTEND_DIR / "index.html"))
