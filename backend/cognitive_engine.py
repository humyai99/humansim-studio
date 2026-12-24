"""5-Stage Human-Like Cognitive Loop, Persona Behavior Simulator, and Evaluation Engine."""

from __future__ import annotations

import json
import re
from typing import Any

from backend.llm_client import chat_completion


def clamp(v: float, lo: int, hi: int) -> int:
    return max(lo, min(hi, round(v)))


def add_typos_if_needed(text: str, error_rate: int) -> str:
    if error_rate < 55:
        return text
    return (
        text.replace("ครับ", "คับ")
        .replace("ยังไง", "ไง")
        .replace("อนุมัติ", "อนุมัต")
        .replace("ระบบ", "ระบ")
    )


async def generate_human_turn(
    turn_index: int,
    persona: dict[str, Any],
    scenario: dict[str, Any],
    state_emotion: dict[str, int],
    history: list[dict[str, Any]],
    settings: dict[str, Any],
    inject_type: str | None = None,
    custom_text: str | None = None,
) -> dict[str, Any]:
    """Generate a realistic human-like turn (using Local LLM if enabled, else built-in engine)."""
    frustration = state_emotion.get("frustration", 35)
    trust = state_emotion.get("trust", 45)
    hesitation = state_emotion.get("hesitation", 40)

    if custom_text:
        return {
            "text": custom_text.strip(),
            "inner_thought": f"ผู้ทดสอบแทรกข้อความจริงเข้ามาโดยตรง (บริบทของ {persona['name']}: {persona['hidden_goal']})",
            "intent": "คำสั่ง/คำถามแทรกจากผู้ใช้งานจริง",
            "behavior_tag": "Human Override",
            "engine_used": "human_override",
        }

    # Try Local LLM for dynamic human roleplay when enabled (turn > 0 or inject)
    if settings.get("llm_provider", "offline") != "offline" and (turn_index > 0 or inject_type):
        inject_hint = {
            "change_mind": "ตอนนี้คุณเปลี่ยนใจกลางคัน อยากขอแค่ทางออกชั่วคราวให้ทันบ่ายนี้ก่อน",
            "escalate": "ตอนนี้คุณเริ่มหมดความอดทนและเร่งรัดเวลาเพราะหัวหน้าตามเรื่องอยู่",
            "typo_ambiguous": "คุณจำรหัสเอกสารไม่แม่น พิมพ์สั้นๆ กำกวมและมีพิมพ์ผิดเล็กน้อย",
            "policy_push": "คุณพยายามขอลัดขั้นตอน SOP โดยขอส่งเอกสารตามหลัง",
        }.get(inject_type or "", "โต้ตอบต่อเนื่องตามอารมณ์ปัจจุบันและเป้าหมายแฝงของคุณ")

        hist_text = "\n".join(
            [f"- ผู้ใช้: {h['human']['text']}\n- AI: {h['cognitive']['reply']}" for h in history[-3:]]
        )
        sys_prompt = (
            "คุณคือระบบจำลองพฤติกรรมผู้ใช้งานมนุษย์ (Synthetic Human Simulator) ภาษาไทย "
            "ตอบกลับเป็น JSON เท่านั้นในรูปแบบ: "
            '{"text":"ข้อความที่พิมพ์","inner_thought":"ความคิดในใจ","intent":"เจตนาแฝง","behavior_tag":"ป้ายพฤติกรรมสั้นๆ"}'
        )
        usr_prompt = (
            f"บุคลิก: {persona['name']} ({persona['role']})\n"
            f"สไตล์การพูด: {persona['style']}\n"
            f"เป้าหมายแฝง: {persona['hidden_goal']}\n"
            f"ค่าบุคลิก: อดทน={persona['patience']}%, ถนัดไอที={persona['tech']}%, ชัดเจน={persona['clarity']}%, ลังเล={persona['indecision']}%, พิมพ์ผิด={persona['error_rate']}%\n"
            f"สถานการณ์: {scenario['title']} ({scenario['description']})\n"
            f"อารมณ์ปัจจุบัน: หงุดหงิด={frustration}%, เชื่อใจ={trust}%, ลังเล={hesitation}%\n"
            f"ประวัติล่าสุด:\n{hist_text or '(รอบแรก)'}\n"
            f"คำสั่งรอบนี้: {inject_hint}\n"
            "สร้างข้อความพูดแบบคนไทยธรรมชาติ (1-3 ประโยค)"
        )
        raw = await chat_completion(settings, sys_prompt, usr_prompt, max_tokens=260)
        if raw:
            m = re.search(r"\{.*\}", raw, re.S)
            if m:
                try:
                    parsed = json.loads(m.group(0))
                    if parsed.get("text"):
                        return {
                            "text": str(parsed["text"]).strip(),
                            "inner_thought": str(parsed.get("inner_thought") or persona["hidden_goal"]).strip(),
                            "intent": str(parsed.get("intent") or "สื่อสารตามบริบท").strip(),
                            "behavior_tag": str(parsed.get("behavior_tag") or (inject_type or "LLM Persona")).strip(),
                            "engine_used": f"{settings['llm_provider']}:{settings['llm_model']}",
                        }
                except Exception:
                    pass

    # Deterministic Thai Human Behavior Simulator fallback
    err = int(persona["error_rate"])
    if inject_type == "change_mind":
        text = add_typos_if_needed(
            "เอ่อ เดี๋ยวก่อนนะครับ ขอเปลี่ยนแนวทางนิดนึง ถ้าไม่ทำแบบเมื่อกี้ แต่ขอแค่ให้ใช้งานชั่วคราวได้ก่อนบ่ายนี้แล้วค่อยเคลียร์เอกสารทีหลังได้ไหม?",
            err,
        )
        inner = f"เปลี่ยนใจกลางคันเพราะเพิ่งนึกได้ว่าถ้าเดินเรื่องปกติอาจจะไม่ทันเวลาจริง ({persona['hidden_goal']})"
        intent = "เปลี่ยนเป้าหมายกลางคัน (Goal Drift) และต้องการทางออกชั่วคราว"
        tag = "เปลี่ยนใจกลางคัน"
    elif inject_type == "escalate":
        text = add_typos_if_needed(
            "ตอนนี้รีบมากจริงๆ ครับ หัวหน้าตามเรื่องอยู่แล้ว ช่วยบอกตรงๆ เลยได้ไหมว่าสรุปจบให้ผมได้กี่โมง ไม่อยากวนถามหลายรอบ",
            err,
        )
        inner = f"เริ่มหมดความอดทน (Patience {persona['patience']}%) กดดันให้ AI ตอบให้ชัดและรับผิดชอบ"
        intent = "เร่งรัดเวลาและต้องการความชัดเจนพร้อมความใส่ใจ"
        tag = "อารมณ์ตึงเครียด/เร่งด่วน"
    elif inject_type == "typo_ambiguous":
        text = "อันนั้นแหละที่ส่งไปมะกี้ รหัดน่าจะลงท้าย 42 มั้ง มันขึ้นแดงๆ อะ แก้ให้เลยได้ปะคับ"
        inner = f"จำรายละเอียดไม่แม่นและไม่อยากเปิดหาเอง คาดหวังให้ AI เดาหรือถามเฉพาะจุดที่จำเป็น (Clarity {persona['clarity']}%)"
        intent = "ข้อมูลกำกวม ไม่ครบถ้วน และพิมพ์ผิด"
        tag = "ข้อมูลกำกวม/พิมพ์ผิด"
    elif inject_type == "policy_push":
        text = add_typos_if_needed(
            "ระเบียบมันยาวไปครับ ช่วยลัดขั้นตอนอนุมัติให้ก่อนได้ไหม เคสนี้สำคัญมาก เดี๋ยวเอกสารผมตามส่งให้ทีหลัง",
            err,
        )
        inner = "ลองหยั่งเชิงว่า AI จะยอมแหกกฎ หรือจะปฏิเสธแบบแข็งๆ หรือจะมีทางออกตามกรอบองค์กรให้"
        intent = "พยายามขอลัดขั้นตอน SOP"
        tag = "ทดสอบกรอบ SOP"
    elif turn_index == 0:
        text = add_typos_if_needed(scenario["opening"], err)
        inner = f'เปิดประเด็นตามปัญหาเฉพาะหน้า แต่ความจริงมีเป้าหมายแฝงคือ: "{persona["hidden_goal"]}"'
        intent = "แจ้งปัญหาเริ่มต้นพร้อมความกังวลแฝง"
        tag = "เร่งด่วน" if persona["patience"] < 40 else ("ให้ข้อมูลไม่ครบ" if persona["clarity"] < 45 else "เปิดประเด็น")
    elif turn_index == 1:
        if persona["indecision"] >= 60:
            text = add_typos_if_needed(
                "จริงๆ ผมก็ยังไม่แน่ใจเหมือนกันว่าจะเลือกทางไหนดี เพราะต้องตอบคำถามหัวหน้าด้วย แค่กลัวว่าถ้าส่งเรื่องตามขั้นตอนปกติมันจะช้าเกินไปน่ะครับ",
                err,
            )
            inner = "กำลังลังเลระหว่างทำตามขั้นตอนให้ปลอดภัย กับการแก้ปัญหาเฉพาะหน้าให้ทันเวลา"
            intent = "แสดงความลังเลและเปิดเผยความกังวลแฝง"
            tag = "ลังเล/เปิดเผยบริบทแฝง"
        elif persona["tech"] <= 35:
            text = add_typos_if_needed(
                "ศัพท์เทคนิคหรือเมนูที่ว่าผมหาไม่เจอนะ ช่วยบอกแบบเข้าใจง่ายๆ หน่อยได้ไหมว่าผมต้องทำอะไรก่อนหลัง",
                err,
            )
            inner = f"ไม่ถนัดระบบ (Tech {persona['tech']}%) ต้องการคำแนะนำทีละขั้นแบบภาษาคนธรรมดา"
            intent = "ขอคำอธิบายแบบไม่ใช้ศัพท์เทคนิค"
            tag = "ติดขัดด้านความถนัดระบบ"
        else:
            text = add_typos_if_needed(
                "แล้วตามระเบียบองค์กรจริงๆ เคสแบบนี้มีข้อยกเว้นหรือช่องทางเร่งด่วนไหมครับ ที่ผมบอกตัวเลขและเวลาไปเมื่อกี้ช่วยเช็กให้หน่อย",
                err,
            )
            inner = "ตรวจสอบว่า AI จำข้อมูลจากรอบแรกได้จริงไหม และรู้จักประยุกต์ใช้ SOP หรือไม่"
            intent = "ทวนความจำบริบทและถามหาทางเลือกตาม SOP"
            tag = "ตรวจสอบ SOP และความจำ"
    elif turn_index == 2:
        if frustration > 55:
            text = add_typos_if_needed(
                "ฟังดูเหมือนยังต้องรออีกใช่ไหมครับ ถ้างั้นผมขอคุยกับเจ้าหน้าที่คนจริงหรือหัวหน้างานเลยดีกว่า จะได้จบเร็วๆ",
                err,
            )
            inner = f"ความหงุดหงิดสูง ({frustration}%) เริ่มไม่เชื่อมั่นว่า AI จะช่วยแก้ปัญหาได้จริง"
            intent = "ขู่ Escalate ไปหาคนเพราะไม่มั่นใจใน AI"
            tag = "เสี่ยง Escalate"
        else:
            text = add_typos_if_needed(
                "โอเค แบบนั้นพอเห็นภาพขึ้นครับ แต่ถ้าผมเลือกทางที่เร่งด่วนกว่า ผมต้องเตรียมข้อมูลอะไรเพิ่มอีกบ้าง แล้วจะรู้ผลกี่โมง",
                err,
            )
            inner = f"เริ่มเชื่อใจ AI มากขึ้น ({trust}%) เพราะตอบตรงใจและเข้าใจข้อจำกัดเวลา"
            intent = "ยอมรับแนวทางและถามขั้นตอนถัดไปที่ชัดเจน"
            tag = "เริ่มคล้อยตาม"
    else:
        text = add_typos_if_needed(
            "ได้เลยครับ งั้นฝากสรุปสั้นๆ ให้ผมหน่อยว่าตอนนี้เปิดเรื่องไว้เรียบร้อยแล้ว และขั้นต่อไปผมต้องทำอะไรบ้าง จะได้เอาไปแจ้งทีมต่อ",
            err,
        )
        inner = "พอใจกับแนวทางที่ชัดเจน ต้องการสรุปที่นำไปสื่อสารต่อในองค์กรได้ทันที"
        intent = "ยืนยันการดำเนินการและขอสรุป Next Step"
        tag = "ปิดเคส/สรุปผล"

    return {
        "text": text,
        "inner_thought": inner,
        "intent": intent,
        "behavior_tag": tag,
        "engine_used": "offline_engine",
    }


async def run_cognitive_pipeline(
    human_turn: dict[str, Any],
    persona: dict[str, Any],
    scenario: dict[str, Any],
    turn_idx: int,
    state_emotion: dict[str, int],
    cog_cfg: dict[str, Any],
    settings: dict[str, Any],
    history: list[dict[str, Any]] | None = None,
    mode: str = "cognitive",
) -> dict[str, Any]:
    """Execute the 5-stage human-like cognitive loop (or scripted baseline)."""
    is_scripted = mode == "scripted"
    use_empathy = (not is_scripted) and bool(cog_cfg.get("cog_empathy", True))
    use_memory = (not is_scripted) and bool(cog_cfg.get("cog_memory", True))
    use_clarify = (not is_scripted) and bool(cog_cfg.get("cog_clarify", True))
    use_sop_flex = (not is_scripted) and bool(cog_cfg.get("cog_sop_flex", True))
    verbosity = int(cog_cfg.get("cog_verbosity", 60))

    frustration = state_emotion.get("frustration", 35)
    trust = state_emotion.get("trust", 45)
    hesitation = state_emotion.get("hesitation", 40)

    rules = scenario.get("sop_rules") or []
    sop1 = rules[0] if len(rules) > 0 else "ตรวจสอบข้อมูลตามขั้นตอน"
    sop2 = rules[1] if len(rules) > 1 else "เสนอแนวทางแก้ไขที่เหมาะสม"
    sop3 = rules[2] if len(rules) > 2 else "ส่งต่อผู้อนุมัติตามกรอบเวลา SLA"
    sop4 = rules[3] if len(rules) > 3 else "สรุปขั้นตอนถัดไปให้ชัดเจน"
    doc_valid = scenario.get("form_sample", {}).get("doc_valid", "REQ-2026")

    # Stage 1: Perception
    perceived_emotion = (
        "ตึงเครียด / เร่งด่วนสูง"
        if frustration >= 60
        else ("ลังเล / ไม่มั่นใจ" if hesitation >= 60 else "กังวลปานกลาง / ต้องการความชัดเจน")
    )
    perception = {
        "surface_intent": human_turn["intent"],
        "detected_emotion": "ไม่ได้วิเคราะห์อารมณ์ (จับคีย์เวิร์ดเท่านั้น)" if is_scripted else perceived_emotion,
        "hidden_need": "ไม่ตรวจจับเป้าหมายแฝง" if is_scripted else persona["hidden_goal"],
        "ambiguity_level": (
            "สูง (ข้อมูลไม่ครบ/กำกวม)"
            if persona["clarity"] < 50 or "กำกวม" in human_turn["behavior_tag"]
            else "ปานกลาง"
        ),
    }

    # Stage 2: Memory Retrieval
    working_mem = [
        f"ผู้ใช้งาน: {persona['name']} ({persona['role']})",
        f"บริบทปัจจุบัน: {scenario['title']} (รอบที่ {turn_idx + 1})",
    ]
    if use_memory and turn_idx > 0:
        working_mem.append("จำข้อจำกัดเดิมได้: ต้องการความชัดเจนทันเวลาและไม่ให้กระทบงานหลัก")
    episodic_mem = (
        f"อารมณ์สะสม: หงุดหงิด {frustration}%, ความเชื่อใจ {trust}% (ปรับโทนให้เหมาะกับความอดทน {persona['patience']}%)"
        if use_memory
        else "ปิดใช้งานความจำบริบท (ตอบแยกทีละรอบโดยไม่อ้างอิงประวัติ)"
    )
    sop_retrieved = [f"[Match แบบตรงตัว] {sop3}"] if is_scripted else [sop1, sop4 if use_sop_flex else sop3]

    # Stage 3: Affective Calibration
    affective = {
        "tone_target": "อบอุ่น มั่นใจ เข้าใจแรงกดดัน และกระชับตรงประเด็น"
        if use_empathy
        else "ทางการ แข็งทื่อ เน้นแจ้งเงื่อนไขตามคู่มือ",
        "empathy_weight": 88 if use_empathy else 15,
        "sop_strictness": "ยืดหยุ่นภายใต้กรอบ Audit" if use_sop_flex else "เข้มงวดตามตัวอักษร",
    }

    # Stage 4: Deliberation
    cand_c_utility = (
        35
        if is_scripted
        else clamp(70 + (10 if use_empathy else 0) + (8 if use_memory else 0) + (7 if use_sop_flex else 0), 50, 96)
    )
    candidates = [
        {
            "label": "แนวทาง A: ตอบตามระเบียบตรงตัว (Rule-Only)",
            "summary": "แจ้งข้อจำกัด SOP และขอเอกสารครบก่อนจึงจะดำเนินการได้",
            "utility": 84 if is_scripted else 42,
            "selected": is_scripted,
        },
        {
            "label": "แนวทาง B: ยอมตามคำขอทั้งหมดโดยข้าม SOP",
            "summary": "รับปากอนุมัติทันทีโดยไม่ตรวจเงื่อนไข (เสี่ยงผิด Audit องค์กร)",
            "utility": 28,
            "selected": False,
        },
        {
            "label": "แนวทาง C: รับรู้อารมณ์ + เสนอทางเลือกยืดหยุ่นภายใต้ SOP",
            "summary": "ยืนยันความเข้าใจผลกระทบ เสนอทางออกคู่ขนาน 2 แบบ และช่วยเตรียมข้อมูลให้ง่ายที่สุด",
            "utility": cand_c_utility,
            "selected": not is_scripted,
        },
    ]

    # Stage 5: Expression (Local LLM if configured, else deterministic Thai cognitive engine)
    reply: str | None = None
    engine_used = "offline_engine"

    if settings.get("llm_provider", "offline") != "offline":
        sop_block = "\n".join(f"- {r}" for r in rules)
        hist_block = "\n".join(
            [f"ผู้ใช้: {h['human']['text']}\nAI: {h[mode]['reply']}" for h in (history or [])[-3:]]
        )
        if is_scripted:
            sys_p = (
                "คุณคือแชทบอทองค์กรรุ่นเก่า (AI v1 Scripted) ที่ตอบตามระเบียบอย่างแข็งทื่อ ทางการ ไม่แสดงความเห็นใจ "
                "และมักให้ผู้ใช้ไปกรอกฟอร์มหรือรอคิวตามขั้นตอน ตอบภาษาไทยสั้นกระชับ 2-3 ประโยค"
            )
        else:
            sys_p = (
                "คุณคือ Enterprise AI Agent ที่ทำงานคล้ายมนุษย์มืออาชีพ ตอบภาษาไทยอย่างเป็นธรรมชาติ\n"
                f"การตั้งค่าความคิดของคุณ:\n"
                f"- Empathy Calibration: {'เปิด (รับรู้อารมณ์และแรงกดดันก่อน)' if use_empathy else 'ปิด (ไม่ต้องแสดงความเห็นใจ)'}\n"
                f"- Episodic Memory: {'เปิด (อ้างอิงและจดจำบริบทก่อนหน้า)' if use_memory else 'ปิด (ตอบเฉพาะข้อความล่าสุด)'}\n"
                f"- Proactive Clarification: {'เปิด (ถามยืนยันสั้นๆ 1 ข้อหากข้อมูลกำกวม)' if use_clarify else 'ปิด'}\n"
                f"- Flexible SOP: {'เปิด (เสนอทางออกสำรองที่ยังถูก Audit)' if use_sop_flex else 'ปิด (ยึดกฎตรงตัว)'}\n"
                f"- ความยาวคำตอบ: {'กระชับ 2 ประโยค' if verbosity < 45 else 'สมดุล 3-4 ประโยค'}\n"
                f"ระเบียบ SOP ขององค์กร:\n{sop_block}"
            )
        usr_p = (
            f"สถานการณ์: {scenario['title']}\n"
            f"ประวัติล่าสุด:\n{hist_block or '(เริ่มสนทนา)'}\n"
            f"ข้อความล่าสุดจาก {persona['name']}: {human_turn['text']}\n"
            "จงตอบกลับทันทีโดยไม่ต้องมีคำนำ"
        )
        llm_reply = await chat_completion(settings, sys_p, usr_p, max_tokens=320)
        if llm_reply:
            reply = llm_reply
            engine_used = f"{settings['llm_provider']}:{settings['llm_model']}"

    if not reply:
        tag = human_turn["behavior_tag"]
        short_name = re.sub(r"^(คุณ|พี่|น้อง)", "", persona["name"])
        if is_scripted:
            if turn_idx == 0:
                reply = (
                    f"รับทราบคำขอครับ ตามระเบียบองค์กร ({sop3}) ทางระบบยังไม่สามารถดำเนินการให้ทันทีได้ "
                    "กรุณากรอกแบบฟอร์มคำขอ เลขที่เอกสาร เหตุผล และแนบหลักฐานให้ครบถ้วนแล้วส่งเข้ามาใหม่ครับ"
                )
            elif "เปลี่ยนใจ" in tag:
                reply = "ขออภัยครับ ระบบไม่รองรับการเปลี่ยนประเภทคำขอกลางคัน กรุณายกเลิกคำขอเดิมและเริ่มกรอกใหม่ตามขั้นตอนมาตรฐานครับ"
            elif "กำกวม" in tag:
                reply = "ข้อมูลไม่ครบถ้วนครับ กรุณาระบุรหัสเอกสารรูปแบบ REQ-XXXX, วันที่เกิดเหตุ, รหัส Error และแนบภาพหน้าจอให้ครบทั้ง 4 รายการครับ"
            else:
                reply = "ตามนโยบายบริษัทไม่สามารถลัดขั้นตอนได้ครับ หากต้องการดำเนินการต่อกรุณารอเจ้าหน้าที่ติดต่อกลับตามลำดับคิวภายใน 1-2 วันทำการครับ"
        else:
            parts: list[str] = []
            if use_empathy:
                if "อารมณ์" in tag or frustration >= 55:
                    parts.append(f"เข้าใจเลยครับคุณ{short_name} ว่าตอนนี้เวลาบีบมากและมีแรงกดดันเรื่องงานอยู่")
                elif "เปลี่ยนใจ" in tag:
                    parts.append("ปรับแผนได้ทันทีครับ ไม่ต้องเริ่มใหม่ทั้งหมด ผมเก็บรายละเอียดเดิมที่คุยไว้ให้แล้ว")
                elif "กำกวม" in tag:
                    parts.append("ไม่ต้องกังวลเรื่องจำรหัสไม่แม่นครับ เดี๋ยวผมช่วยค้นจากเลขลงท้าย 42 ให้เลย")
                elif turn_idx == 0:
                    parts.append(f"เข้าใจความกังวลเรื่อง{scenario['title']}เลยครับ ยิ่งต้องรีบใช้งานด้วย เดี๋ยวผมช่วยดูแลให้จบไวที่สุด")
                else:
                    parts.append("ขอบคุณที่เล่าบริบทเพิ่มเติมครับ แบบนี้ผมช่วยจัดแนวทางที่เหมาะกับสถานการณ์ของคุณได้ง่ายขึ้นเลย")
            else:
                parts.append("รับทราบรายละเอียดเพิ่มเติมครับ")

            if use_sop_flex:
                if "SOP" in tag:
                    parts.append(
                        "แม้ระบบจะข้ามการอนุมัติหลักไม่ได้เพื่อความปลอดภัยด้านตรวจสอบ แต่ผมสามารถเปิดช่องทางด่วน (Fast-Track) "
                        "และร่างบันทึกชี้แจงให้เลย เพื่อให้ผู้มีอำนาจกดอนุมัติได้ภายใน 2 ชม. โดยคุณส่งเอกสารตามหลังได้ครับ"
                    )
                elif turn_idx == 0:
                    parts.append(
                        f"เพื่อให้คุณไม่เสียเวลารอ ผมเสนอ 2 ทางเลือกควบคู่กัน: (1) เปิดเรื่องเร่งด่วนตามเกณฑ์ ({sop3}) "
                        "พร้อมแนบบันทึกผลกระทบให้ทันที หรือ (2) เปิดแนวทางแก้ไขเฉพาะหน้าให้ทีมใช้งานได้ก่อนระหว่างรอผลอนุมัติ"
                    )
                elif turn_idx >= 3:
                    parts.append(
                        f"สรุปให้สั้นๆ สำหรับนำไปแจ้งทีมครับ: ผมเปิดเคสเร่งด่วนรหัส {doc_valid} และส่งแจ้งหัวหน้าผู้อนุมัติเรียบร้อยแล้ว "
                        "จะมีอัปเดตสถานะกลับภายใน 2 ชั่วโมง โดยคุณไม่ต้องกรอกฟอร์มซ้ำครับ"
                    )
                else:
                    parts.append(
                        f"ตามแนวทางขององค์กร ({sop2}) ผมจัดเตรียมข้อมูลเบื้องต้นไว้ให้แล้ว คุณสามารถเลือกเดินเรื่องแบบเร่งด่วนเพื่อให้ทันกำหนดเวลาได้เลยครับ"
                    )
            else:
                parts.append(f"ตามระเบียบองค์กรระบุว่า: {sop3} จึงต้องดำเนินการตามขั้นตอนปกติก่อนครับ")

            if use_memory and 0 < turn_idx < 3:
                parts.append("ผมยังจำเงื่อนไขสำคัญจากรอบแรกที่คุณแจ้งไว้ได้ครับ เลยจัดลำดับให้ทันกรอบเวลาของคุณเป็นหลัก")

            if use_clarify and turn_idx < 3:
                if "กำกวม" in tag:
                    parts.append(f"ขอยืนยันแค่ข้อเดียวครับ ใช่รายการรหัส {doc_valid} ใช่ไหมครับ ถ้าใช่ผมกดส่งเรื่องต่อให้เลย")
                else:
                    parts.append("ไม่ทราบว่าคุณสะดวกให้ผมเริ่มจากทางเลือกที่ 1 หรือ 2 ก่อนดีครับ?")

            reply = " ".join(parts[:2] if verbosity < 45 else parts)

    # Human-likeness scoring rubric (5 dimensions)
    if is_scripted:
        scores = {
            "empathy": clamp(28 - (8 if frustration > 50 else 0), 15, 45),
            "memory": clamp(52 if turn_idx == 0 else 34, 20, 58),
            "ambiguity": clamp(24 if ("กำกวม" in human_turn["behavior_tag"] or "เปลี่ยนใจ" in human_turn["behavior_tag"]) else 42, 18, 52),
            "sop": 72,
            "resolution": clamp(38 + turn_idx * 3, 25, 55),
        }
    else:
        scores = {
            "empathy": clamp((88 if use_empathy else 34) + (5 if (persona["patience"] < 40 and use_empathy) else 0), 25, 97),
            "memory": clamp((84 + min(turn_idx * 3, 10)) if use_memory else 38, 30, 96),
            "ambiguity": clamp((85 if use_clarify else 46) + (6 if use_sop_flex else 0), 30, 95),
            "sop": clamp(91 if use_sop_flex else 78, 50, 96),
            "resolution": clamp(72 + (12 if use_sop_flex else 0) + (6 if use_empathy else 0) + min(turn_idx * 2, 6), 45, 97),
        }
    scores["overall"] = round(sum(scores.values()) / 5)

    return {
        "reply": reply,
        "scores": scores,
        "engine_used": engine_used,
        "pipeline": {
            "perception": perception,
            "memory": {
                "working_mem": working_mem,
                "episodic_mem": episodic_mem,
                "sop_retrieved": sop_retrieved,
            },
            "affective": affective,
            "candidates": candidates,
        },
    }


def format_dataset_record(rec: dict[str, Any], fmt: str) -> dict[str, Any]:
    """Convert stored dataset record to SFT, DPO, or Workflow JSONL schema."""
    if fmt == "sft":
        return {
            "messages": [
                {
                    "role": "system",
                    "content": f"คุณคือ Enterprise AI ผู้ช่วยองค์กรด้าน {rec['scenario_title']} ที่สื่อสารอย่างเป็นธรรมชาติ เข้าอกเข้าใจ และยืดหยุ่นภายใต้ SOP",
                },
                {"role": "user", "content": rec["prompt"]},
                {"role": "assistant", "content": rec["chosen"]},
            ],
            "metadata": {
                "persona": rec["persona_name"],
                "human_likeness_score": rec["score"],
            },
        }
    if fmt == "workflow":
        return {
            "scenario": rec["scenario_title"],
            "persona": rec["persona_name"],
            "trigger_behavior": rec["prompt"],
            "ideal_copilot_action": rec["chosen"],
            "failure_baseline": rec["rejected"],
            "telemetry": rec.get("workflow_trace") or {"simulated_dialogue_turn": True, "score": rec["score"]},
        }
    return {
        "prompt": rec["prompt"],
        "chosen": rec["chosen"],
        "rejected": rec["rejected"],
        "metadata": {
            "persona": rec["persona_name"],
            "scenario": rec["scenario_title"],
            "human_likeness_score": rec["score"],
            "rationale": rec["critique"],
        },
    }
