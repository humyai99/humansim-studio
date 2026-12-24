"""SQLite persistence layer for HumanSim Studio (100% local on-device storage)."""

from __future__ import annotations

import json
import os
import sqlite3
import time
from pathlib import Path
from typing import Any

from backend.seed_data import DEFAULT_DATASETS, DEFAULT_PERSONAS, DEFAULT_SCENARIOS, DEFAULT_SETTINGS

BASE_DIR = Path(__file__).resolve().parent.parent


def get_db_path() -> Path:
    env_path = os.environ.get("HUMANSIM_DB_PATH")
    if env_path:
        p = Path(env_path)
    else:
        p = BASE_DIR / "data" / "humansim.db"
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(str(get_db_path()))
    conn.row_factory = sqlite3.Row
    return conn


def _load_dotenv_into_environ() -> None:
    """Load key=value pairs from project .env file if present (without overriding existing env)."""
    env_file = BASE_DIR / ".env"
    if not env_file.exists():
        return
    try:
        for raw_line in env_file.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            k = k.strip()
            v = v.strip().strip('"').strip("'")
            if k and k not in os.environ:
                os.environ[k] = v
    except Exception:
        pass


def _env_settings_overrides() -> dict[str, Any]:
    """Read optional OpenAI-compatible / LLM settings from .env or OS environment variables."""
    _load_dotenv_into_environ()
    overrides: dict[str, Any] = {}
    base_url = os.environ.get("HUMANSIM_LLM_BASE_URL") or os.environ.get("OPENAI_BASE_URL")
    api_key = os.environ.get("HUMANSIM_LLM_API_KEY") or os.environ.get("OPENAI_API_KEY")
    model = os.environ.get("HUMANSIM_LLM_MODEL") or os.environ.get("OPENAI_MODEL")
    provider = os.environ.get("HUMANSIM_LLM_PROVIDER")

    if base_url:
        overrides["llm_base_url"] = base_url.strip()
    if api_key:
        overrides["llm_api_key"] = api_key.strip()
    if model:
        overrides["llm_model"] = model.strip()
    if provider:
        overrides["llm_provider"] = provider.strip()
    elif base_url or api_key:
        overrides["llm_provider"] = "openai_compatible"
    return overrides


def init_db() -> None:
    """Create tables if needed and seed starter enterprise data on first run."""
    env_overrides = _env_settings_overrides()
    with get_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS personas (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                role TEXT NOT NULL,
                hidden_goal TEXT NOT NULL,
                style TEXT NOT NULL,
                patience INTEGER NOT NULL,
                tech INTEGER NOT NULL,
                clarity INTEGER NOT NULL,
                indecision INTEGER NOT NULL,
                error_rate INTEGER NOT NULL,
                updated_at REAL NOT NULL
            );

            CREATE TABLE IF NOT EXISTS scenarios (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                domain TEXT NOT NULL,
                category_key TEXT NOT NULL,
                description TEXT NOT NULL,
                opening TEXT NOT NULL,
                sop_rules_json TEXT NOT NULL,
                form_sample_json TEXT NOT NULL,
                updated_at REAL NOT NULL
            );

            CREATE TABLE IF NOT EXISTS datasets (
                id TEXT PRIMARY KEY,
                record_type TEXT NOT NULL,
                approved INTEGER NOT NULL DEFAULT 1,
                score INTEGER NOT NULL,
                persona_name TEXT NOT NULL,
                scenario_title TEXT NOT NULL,
                prompt TEXT NOT NULL,
                chosen TEXT NOT NULL,
                rejected TEXT NOT NULL,
                critique TEXT NOT NULL,
                workflow_trace_json TEXT,
                created_at REAL NOT NULL
            );
            """
        )

        # Seed default settings, then apply explicit .env / env overrides
        for k, v in DEFAULT_SETTINGS.items():
            conn.execute(
                "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)",
                (k, json.dumps(v, ensure_ascii=False)),
            )
        for k, v in env_overrides.items():
            if k in DEFAULT_SETTINGS:
                conn.execute(
                    "INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                    (k, json.dumps(v, ensure_ascii=False)),
                )

        # Seed personas if empty
        if conn.execute("SELECT COUNT(*) FROM personas").fetchone()[0] == 0:
            now = time.time()
            for p in DEFAULT_PERSONAS:
                conn.execute(
                    """
                    INSERT INTO personas (id, name, role, hidden_goal, style, patience, tech, clarity, indecision, error_rate, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        p["id"],
                        p["name"],
                        p["role"],
                        p["hidden_goal"],
                        p["style"],
                        p["patience"],
                        p["tech"],
                        p["clarity"],
                        p["indecision"],
                        p["error_rate"],
                        now,
                    ),
                )

        # Seed scenarios if empty
        if conn.execute("SELECT COUNT(*) FROM scenarios").fetchone()[0] == 0:
            now = time.time()
            for s in DEFAULT_SCENARIOS:
                conn.execute(
                    """
                    INSERT INTO scenarios (id, title, domain, category_key, description, opening, sop_rules_json, form_sample_json, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        s["id"],
                        s["title"],
                        s["domain"],
                        s["category_key"],
                        s["description"],
                        s["opening"],
                        json.dumps(s["sop_rules"], ensure_ascii=False),
                        json.dumps(s["form_sample"], ensure_ascii=False),
                        now,
                    ),
                )

        # Seed datasets if empty
        if conn.execute("SELECT COUNT(*) FROM datasets").fetchone()[0] == 0:
            now = time.time()
            for idx, d in enumerate(DEFAULT_DATASETS):
                conn.execute(
                    """
                    INSERT INTO datasets (id, record_type, approved, score, persona_name, scenario_title, prompt, chosen, rejected, critique, workflow_trace_json, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        d["id"],
                        d["record_type"],
                        1 if d["approved"] else 0,
                        d["score"],
                        d["persona_name"],
                        d["scenario_title"],
                        d["prompt"],
                        d["chosen"],
                        d["rejected"],
                        d["critique"],
                        json.dumps(d["workflow_trace"], ensure_ascii=False) if d["workflow_trace"] else None,
                        now - idx,
                    ),
                )


# -------------------- SETTINGS --------------------
def get_settings() -> dict[str, Any]:
    result = dict(DEFAULT_SETTINGS)
    with get_conn() as conn:
        for row in conn.execute("SELECT key, value FROM settings"):
            try:
                result[row["key"]] = json.loads(row["value"])
            except json.JSONDecodeError:
                result[row["key"]] = row["value"]
    return result


def update_settings(updates: dict[str, Any]) -> dict[str, Any]:
    with get_conn() as conn:
        for k, v in updates.items():
            if k in DEFAULT_SETTINGS:
                conn.execute(
                    "INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                    (k, json.dumps(v, ensure_ascii=False)),
                )
    return get_settings()


# -------------------- PERSONAS --------------------
def list_personas() -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM personas ORDER BY id ASC").fetchall()
        return [dict(r) for r in rows]


def get_persona(persona_id: str) -> dict[str, Any] | None:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM personas WHERE id = ?", (persona_id,)).fetchone()
        return dict(row) if row else None


def upsert_persona(p: dict[str, Any]) -> dict[str, Any]:
    now = time.time()
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO personas (id, name, role, hidden_goal, style, patience, tech, clarity, indecision, error_rate, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                name = excluded.name,
                role = excluded.role,
                hidden_goal = excluded.hidden_goal,
                style = excluded.style,
                patience = excluded.patience,
                tech = excluded.tech,
                clarity = excluded.clarity,
                indecision = excluded.indecision,
                error_rate = excluded.error_rate,
                updated_at = excluded.updated_at
            """,
            (
                p["id"],
                p["name"],
                p["role"],
                p["hidden_goal"],
                p["style"],
                int(p["patience"]),
                int(p["tech"]),
                int(p["clarity"]),
                int(p["indecision"]),
                int(p["error_rate"]),
                now,
            ),
        )
    return get_persona(p["id"]) or p


# -------------------- SCENARIOS --------------------
def _row_to_scenario(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "title": row["title"],
        "domain": row["domain"],
        "category_key": row["category_key"],
        "description": row["description"],
        "opening": row["opening"],
        "sop_rules": json.loads(row["sop_rules_json"]),
        "form_sample": json.loads(row["form_sample_json"]),
        "updated_at": row["updated_at"],
    }


def list_scenarios() -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM scenarios ORDER BY id ASC").fetchall()
        return [_row_to_scenario(r) for r in rows]


def get_scenario(scenario_id: str) -> dict[str, Any] | None:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM scenarios WHERE id = ?", (scenario_id,)).fetchone()
        return _row_to_scenario(row) if row else None


def upsert_scenario(s: dict[str, Any]) -> dict[str, Any]:
    now = time.time()
    form_sample = s.get("form_sample") or {
        "doc_valid": "REQ-7701",
        "doc_typo": "7701-req",
        "amount_valid": "45000",
        "amount_typo": "45k",
        "reason": s.get("description", "คำขอเร่งด่วนตามสถานการณ์ที่กำหนดเอง"),
    }
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO scenarios (id, title, domain, category_key, description, opening, sop_rules_json, form_sample_json, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                title = excluded.title,
                domain = excluded.domain,
                category_key = excluded.category_key,
                description = excluded.description,
                opening = excluded.opening,
                sop_rules_json = excluded.sop_rules_json,
                form_sample_json = excluded.form_sample_json,
                updated_at = excluded.updated_at
            """,
            (
                s["id"],
                s["title"],
                s["domain"],
                s.get("category_key", "urgent_refund"),
                s["description"],
                s["opening"],
                json.dumps(s["sop_rules"], ensure_ascii=False),
                json.dumps(form_sample, ensure_ascii=False),
                now,
            ),
        )
    return get_scenario(s["id"]) or s


# -------------------- DATASETS --------------------
def _row_to_dataset(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "record_type": row["record_type"],
        "approved": bool(row["approved"]),
        "score": row["score"],
        "persona_name": row["persona_name"],
        "scenario_title": row["scenario_title"],
        "prompt": row["prompt"],
        "chosen": row["chosen"],
        "rejected": row["rejected"],
        "critique": row["critique"],
        "workflow_trace": json.loads(row["workflow_trace_json"]) if row["workflow_trace_json"] else None,
        "created_at": row["created_at"],
    }


def list_datasets(min_score: int = 0) -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM datasets WHERE score >= ? ORDER BY created_at DESC",
            (int(min_score),),
        ).fetchall()
        return [_row_to_dataset(r) for r in rows]


def insert_dataset(d: dict[str, Any]) -> dict[str, Any]:
    now = time.time()
    rec_id = d.get("id") or f"ds-{int(now * 1000)}"
    with get_conn() as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO datasets (id, record_type, approved, score, persona_name, scenario_title, prompt, chosen, rejected, critique, workflow_trace_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                rec_id,
                d.get("record_type", "dpo"),
                1 if d.get("approved", True) else 0,
                int(d.get("score", 80)),
                d["persona_name"],
                d["scenario_title"],
                d["prompt"],
                d["chosen"],
                d["rejected"],
                d.get("critique", ""),
                json.dumps(d["workflow_trace"], ensure_ascii=False) if d.get("workflow_trace") else None,
                now,
            ),
        )
        row = conn.execute("SELECT * FROM datasets WHERE id = ?", (rec_id,)).fetchone()
        return _row_to_dataset(row)


def toggle_dataset_approved(dataset_id: str, approved: bool) -> dict[str, Any] | None:
    with get_conn() as conn:
        conn.execute("UPDATE datasets SET approved = ? WHERE id = ?", (1 if approved else 0, dataset_id))
        row = conn.execute("SELECT * FROM datasets WHERE id = ?", (dataset_id,)).fetchone()
        return _row_to_dataset(row) if row else None


def delete_dataset(dataset_id: str) -> bool:
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM datasets WHERE id = ?", (dataset_id,))
        return cur.rowcount > 0
