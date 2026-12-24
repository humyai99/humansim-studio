"""Automated verification tests for HumanSim Studio Local backend & API."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient


class TestHumanSimLocalAPI(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_file = Path(self._tmpdir.name) / "test_humansim.db"
        os.environ["HUMANSIM_DB_PATH"] = str(self.db_file)

        from backend.main import app

        self.client_cm = TestClient(app)
        self.client = self.client_cm.__enter__()

    def tearDown(self) -> None:
        self.client_cm.__exit__(None, None, None)
        self._tmpdir.cleanup()

    def test_health_and_frontend_served(self) -> None:
        r = self.client.get("/api/health")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["status"], "ok")

        page = self.client.get("/")
        self.assertEqual(page.status_code, 200)
        self.assertIn("HumanSim Studio", page.text)

    def test_bootstrap_and_custom_persona_scenario_persistence(self) -> None:
        boot = self.client.get("/api/bootstrap").json()
        self.assertGreaterEqual(len(boot["personas"]), 4)
        self.assertGreaterEqual(len(boot["scenarios"]), 4)
        self.assertGreaterEqual(len(boot["datasets"]), 3)

        # Create custom persona
        p_resp = self.client.post(
            "/api/personas",
            json={
                "name": "คุณธนา (ทดสอบ)",
                "role": "ผู้จัดการบัญชี",
                "hidden_goal": "ต้องการความถูกต้อง 100%",
                "style": "ละเอียด",
                "patience": 50,
                "tech": 70,
                "clarity": 85,
                "indecision": 20,
                "error_rate": 15,
            },
        )
        self.assertEqual(p_resp.status_code, 200)
        new_p = p_resp.json()
        self.assertEqual(new_p["name"], "คุณธนา (ทดสอบ)")

        # Create custom scenario
        s_resp = self.client.post(
            "/api/scenarios",
            json={
                "title": "ตรวจสอบใบวางบิลเร่งด่วน",
                "domain": "Finance",
                "category_key": "urgent_refund",
                "description": "ใบวางบิลยอดไม่ตรง PO",
                "opening": "ยอดในใบวางบิลไม่ตรงกับ PO ครับ ช่วยตรวจให้ด่วนหน่อย",
                "sop_rules": ["ตรวจเลข PO", "ยืนยันยอดกับฝ่ายจัดซื้อ"],
            },
        )
        self.assertEqual(s_resp.status_code, 200)
        self.assertEqual(s_resp.json()["title"], "ตรวจสอบใบวางบิลเร่งด่วน")

    def test_simulation_step_and_cognitive_inspect(self) -> None:
        step = self.client.post(
            "/api/simulate/step",
            json={
                "persona_id": "p1",
                "scenario_id": "s1",
                "ai_mode": "ab",
                "turn_index": 0,
                "inject_type": "change_mind",
            },
        )
        self.assertEqual(step.status_code, 200)
        data = step.json()
        self.assertIn("human", data)
        self.assertIn("cognitive", data)
        self.assertIn("scripted", data)
        self.assertGreater(
            data["cognitive"]["scores"]["overall"],
            data["scripted"]["scores"]["overall"],
        )

        # Cognitive inspect with empathy OFF should drop empathy score
        insp_on = self.client.post(
            "/api/cognitive/inspect",
            json={
                "persona_id": "p1",
                "scenario_id": "s1",
                "turn_index": 0,
                "human_turn": data["human"],
                "cog_config": {"cog_empathy": True, "cog_memory": True, "cog_clarify": True, "cog_sop_flex": True, "cog_verbosity": 60},
            },
        ).json()
        insp_off = self.client.post(
            "/api/cognitive/inspect",
            json={
                "persona_id": "p1",
                "scenario_id": "s1",
                "turn_index": 0,
                "human_turn": data["human"],
                "cog_config": {"cog_empathy": False, "cog_memory": False, "cog_clarify": False, "cog_sop_flex": False, "cog_verbosity": 35},
            },
        ).json()
        self.assertGreater(insp_on["scores"]["overall"], insp_off["scores"]["overall"])

    def test_dataset_batch_and_jsonl_export(self) -> None:
        batch = self.client.post("/api/datasets/generate-batch")
        self.assertEqual(batch.status_code, 200)
        self.assertEqual(len(batch.json()["created"]), 4)

        for fmt in ("dpo", "sft", "workflow"):
            exp = self.client.get(f"/api/datasets/export?fmt={fmt}&min_score=50")
            self.assertEqual(exp.status_code, 200)
            lines = [ln for ln in exp.text.strip().splitlines() if ln.strip()]
            self.assertGreaterEqual(len(lines), 3)
            sample = json.loads(lines[0])
            if fmt == "sft":
                self.assertIn("messages", sample)
            elif fmt == "dpo":
                self.assertIn("chosen", sample)
                self.assertIn("rejected", sample)
            else:
                self.assertIn("trigger_behavior", sample)

    def test_settings_and_offline_llm_test(self) -> None:
        upd = self.client.put("/api/settings", json={"llm_provider": "offline", "temperature": 0.5})
        self.assertEqual(upd.status_code, 200)
        self.assertEqual(upd.json()["temperature"], 0.5)

        t_res = self.client.post("/api/llm/test", json={"llm_provider": "offline"})
        self.assertEqual(t_res.status_code, 200)
        self.assertTrue(t_res.json()["ok"])

    def test_openai_compatible_normalization_and_settings(self) -> None:
        from backend.llm_client import _normalize_openai_base

        self.assertEqual(_normalize_openai_base("http://127.0.0.1:8000"), "http://127.0.0.1:8000/v1")
        self.assertEqual(_normalize_openai_base("http://127.0.0.1:8000/v1/"), "http://127.0.0.1:8000/v1")
        self.assertEqual(
            _normalize_openai_base("https://openrouter.ai/api/v1/chat/completions"),
            "https://openrouter.ai/api/v1",
        )
        upd = self.client.put(
            "/api/settings",
            json={
                "llm_provider": "openai_compatible",
                "llm_base_url": "http://127.0.0.1:8000/v1",
                "llm_model": "qwen2.5-7b-instruct",
            },
        )
        self.assertEqual(upd.status_code, 200)
        self.assertEqual(upd.json()["llm_provider"], "openai_compatible")
        self.assertEqual(upd.json()["llm_model"], "qwen2.5-7b-instruct")


if __name__ == "__main__":
    unittest.main()
