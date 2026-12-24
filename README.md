# HumanSim Studio Local (On-Device Edition)

**ระบบจำลองพฤติกรรมมนุษย์เพื่อพัฒนา ทดสอบ และฝึกสอน AI องค์กรให้ทำงานคล้ายคน** — ออกแบบมาให้ **ติดตั้งและรันบนเครื่องผู้ใช้ 100%** เพื่อความปลอดภัยของข้อมูลองค์กร (Zero Cloud Leakage / PDPA-Friendly)

## จุดเด่นสำหรับการนำไปใช้จริงในองค์กร
- **100% On-Device & Offline UI**: ทำงานผ่าน `http://127.0.0.1:8765` บนเครื่องผู้ใช้เท่านั้น ไม่มี CDN ภายนอก ข้อมูลไม่หลุดออกนอกเครือข่ายบริษัท
- **เก็บข้อมูลถาวรใน SQLite (`data/humansim.db`)**: เก็บ Persona, สถานการณ์, กฎ SOP และชุดข้อมูลฝึกสอนไว้บนเครื่อง
- **เชื่อมต่อ Local LLM ได้ทันที**:
  - **Ollama** (`http://127.0.0.1:11434`) — สแกนหาโมเดลในเครื่องอัตโนมัติใน 1 คลิก
  - **LM Studio** (`http://127.0.0.1:1234/v1`)
  - **OpenAI-Compatible Intranet Server** (เช่น vLLM / LiteLLM ภายในบริษัท)
  - **Offline Built-in Engine**: ทำงานได้ทันทีแม้เครื่องพนักงานไม่มี GPU หรือยังไม่ได้ติดตั้ง Ollama

## 4 โมดูลหลัก + ตัวปรับแต่ง
1. **สนามจำลองและประเมิน AI (Arena & A/B Eval)**: จำลองผู้ใช้หลายบุคลิกโต้ตอบกับ AI v1 (Scripted) เทียบกับ AI v2 (Cognitive) พร้อมแทรกพฤติกรรมคนจริง (เปลี่ยนใจกลางคัน, เร่งด่วน/หงุดหงิด, พิมพ์ผิด/กำกวม, ขอลัดขั้นตอน SOP) และกราฟเรดาร์ 5 มิติ
2. **วงจรความคิดแบบคน (5-Stage Cognitive Loop)**: เจาะลึก Perception → Memory (Working/Episodic/SOP) → Affective Calibration → Deliberation → Natural Expression พร้อมสวิตช์ปรับจูนและบันทึกค่าลง SQLite
3. **จำลอง Workflow & UI (Behavior Sandbox)**: จำลองเคอร์เซอร์มนุษย์กรอกฟอร์มองค์กร พิมพ์ผิด ลังเล Rage-Click และเปรียบเทียบผลเมื่อเปิด/ปิด AI Copilot
4. **ชุดข้อมูลฝึกสอน AI (Synthetic Dataset Studio)**: แปลงผลการจำลองเป็น **DPO/RLHF Pairs**, **SFT Messages**, หรือ **Workflow Trajectory** แล้วดาวน์โหลดเป็นไฟล์ `.jsonl` สำหรับนำไป Fine-tune (Unsloth / Llama Factory / OpenAI / Gemini)
5. **ตั้งค่า Persona & SOP Builder**: เพิ่มและแก้ไขบุคลิกผู้ใช้และกฎ SOP ขององค์กรเองได้ทั้งหมด

---

## วิธีติดตั้งและใช้งานบน Windows (แนะนำ)

### ขั้นที่ 1: เตรียมเครื่อง
1. ติดตั้ง **Python 3.10 ขึ้นไป** จาก [python.org](https://www.python.org/downloads/) *(อย่าลืมติ๊กช่อง **Add python.exe to PATH**)*
2. *(ทางเลือกสำหรับใช้โมเดล AI จริงบนเครื่อง)* ติดตั้ง **Ollama** จาก [ollama.com/download](https://ollama.com/download) แล้วเปิด Command Prompt รัน:
   ```bat
   ollama pull qwen2.5:7b
   ```
   *(หรือใช้โมเดลภาษาไทย/รุ่นเบาตามสเปกเครื่อง เช่น `qwen2.5:3b`, `llama3.2:3b`, `gemma2:9b`)*

### ขั้นที่ 2: ติดตั้งและตั้งค่า OpenAI-Compatible
1. ดาวน์โหลดหรือ `git clone` โปรเจกต์นี้ลงเครื่อง
2. ดับเบิลคลิกไฟล์ **`install.bat`** (ติดตั้งแพ็กเกจครั้งเดียว)
3. **กรณีใช้ OpenAI-Compatible (vLLM / LiteLLM / LM Studio / Typhoon / OpenRouter / OpenAI)**:
   - ดับเบิลคลิกไฟล์ **`setup_openai_compatible.bat`** เพื่อกรอก `Base URL`, `Model ID`, และ `API Key` (ระบบจะสร้างไฟล์ `.env` ให้อัตโนมัติ)
   - หรือคัดลอกไฟล์ `.env.example` เป็น `.env` แล้วแก้ไขค่าในไฟล์โดยตรง
4. ดับเบิลคลิกไฟล์ **`start.bat`** — ระบบจะเปิดหน้าเว็บ `http://127.0.0.1:8765` ขึ้นมาให้อัตโนมัติ

### ขั้นที่ 3: ปรับเปลี่ยนโมเดลและทดสอบการเชื่อมต่อในหน้าเว็บ
1. คลิกปุ่มสถานะ LLM ที่มุมขวาบน
2. เลือก Preset ยอดนิยม (`vLLM / LocalAI`, `LM Studio`, `Ollama (/v1)`, `Typhoon`, `OpenRouter`, `OpenAI`) หรือกรอกเอง
3. กด **ทดสอบการเชื่อมต่อ & ดึงรายชื่อโมเดล** → คลิกเลือกโมเดลที่พบ → กด **บันทึกการตั้งค่า**

---

## วิธีติดตั้งบน macOS / Linux
```bash
chmod +x install.sh start.sh
./install.sh
./start.sh
```

## โครงสร้างโปรเจกต์
```text
humansim-studio/
├── install.bat / start.bat     # สคริปต์ติดตั้งและเปิดใช้งานบน Windows
├── install.sh  / start.sh      # สคริปต์ติดตั้งและเปิดใช้งานบน macOS / Linux
├── requirements.txt            # Python dependencies (เบา ติดตั้งเร็ว)
├── backend/
│   ├── main.py                 # FastAPI server + REST API + Static UI
│   ├── db.py                   # SQLite local persistence (data/humansim.db)
│   ├── llm_client.py           # ตัวเชื่อม Ollama / LM Studio / Intranet LLM
│   ├── cognitive_engine.py     # 5-Stage Cognitive Loop + Evaluator + JSONL Formatter
│   └── seed_data.py            # ข้อมูลเริ่มต้น Persona / SOP / Dataset
├── frontend/
│   ├── index.html              # หน้าเว็บหลัก (100% Offline ไม่มี CDN ภายนอก)
│   ├── styles.css              # ธีมสว่าง/มืด
│   └── app.js                  # ตัวควบคุม UI เชื่อมต่อ Local API
└── tests/
    └── test_api.py             # ชุดทดสอบอัตโนมัติ (API, SQLite, Simulation, Export)
```
