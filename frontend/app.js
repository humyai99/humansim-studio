/* HumanSim Studio Local — Frontend Controller connected to FastAPI + SQLite + Local LLM */
(() => {
  const state = {
    activeTab: 'arena',
    aiMode: 'ab',
    settings: {},
    personas: [],
    scenarios: [],
    datasets: [],
    selectedPersonaId: 'p1',
    selectedScenarioId: 's1',
    selectedCogTurnIdx: 0,
    dsFormat: 'dpo',
    dsMinScore: 65,
    selectedDsId: null,
    isRunningStep: false,
    isAutoRunning: false,
    wfRunning: false,
    wfTimers: [],
    arena: {
      turns: [],
      frustration: 35,
      trust: 45,
      hesitation: 40,
      emotionHistory: [{ turn: 0, frustration: 35, trust: 45 }],
      scoresCognitive: { empathy: 0, memory: 0, ambiguity: 0, sop: 0, resolution: 0, overall: 0 },
      scoresScripted: { empathy: 0, memory: 0, ambiguity: 0, sop: 0, resolution: 0, overall: 0 },
      diagnostics: []
    },
    workflow: {
      errors: 0, hesitations: 0, abandonRisk: 12, aiSaves: 0, events: [], completed: false
    }
  };

  const $ = (id) => document.getElementById(id);
  const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, Math.round(v)));
  const getPersona = () => state.personas.find(p => p.id === state.selectedPersonaId) || state.personas[0];
  const getScenario = () => state.scenarios.find(s => s.id === state.selectedScenarioId) || state.scenarios[0];

  function escapeHtml(str) {
    return String(str ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function showToast(msg) {
    const el = $('toast');
    el.textContent = msg;
    el.classList.remove('hidden');
    clearTimeout(el._t);
    el._t = setTimeout(() => el.classList.add('hidden'), 3000);
  }

  async function api(path, opts = {}) {
    const res = await fetch(path, {
      headers: { 'Content-Type': 'application/json', ...(opts.headers || {}) },
      ...opts
    });
    if (!res.ok) {
      const txt = await res.text();
      throw new Error(txt || `HTTP ${res.status}`);
    }
    const ct = res.headers.get('content-type') || '';
    return ct.includes('application/json') ? res.json() : res.text();
  }

  // ==================== THEME ====================
  function initTheme() {
    const saved = localStorage.getItem('humansim_theme') || 'light';
    document.documentElement.setAttribute('data-theme', saved);
  }
  function toggleTheme() {
    const cur = document.documentElement.getAttribute('data-theme') || 'light';
    const next = cur === 'dark' ? 'light' : 'dark';
    document.documentElement.setAttribute('data-theme', next);
    localStorage.setItem('humansim_theme', next);
    drawRadarChart();
    drawEmotionChart();
  }

  // ==================== BOOTSTRAP ====================
  async function loadBootstrap() {
    const data = await api('/api/bootstrap');
    state.settings = data.settings;
    state.personas = data.personas;
    state.scenarios = data.scenarios;
    state.datasets = data.datasets;
    if (state.personas.length && !state.personas.some(p => p.id === state.selectedPersonaId)) {
      state.selectedPersonaId = state.personas[0].id;
    }
    if (state.scenarios.length && !state.scenarios.some(s => s.id === state.selectedScenarioId)) {
      state.selectedScenarioId = state.scenarios[0].id;
    }
    if (state.datasets.length && !state.selectedDsId) {
      state.selectedDsId = state.datasets[0].id;
    }
    updateLlmStatusBadge();
    renderAll();
  }

  function updateLlmStatusBadge() {
    const p = state.settings.llm_provider || 'offline';
    const dot = $('llmStatusDot');
    const lbl = $('llmStatusLabel');
    if (p === 'offline') {
      dot.style.color = 'var(--success)';
      lbl.textContent = 'Offline Engine (ตั้งค่า Ollama)';
    } else {
      dot.style.color = 'var(--primary)';
      lbl.textContent = `${p}: ${state.settings.llm_model || '-'}`;
    }
  }

  // ==================== ARENA ====================
  function resetArena(silent = false) {
    const persona = getPersona();
    if (!persona) return;
    const initF = clamp(100 - persona.patience - 15, 15, 70);
    const initT = clamp(35 + Math.round(persona.patience * 0.25), 25, 65);
    const initH = clamp(persona.indecision, 15, 85);

    state.arena = {
      turns: [],
      frustration: initF,
      trust: initT,
      hesitation: initH,
      emotionHistory: [{ turn: 0, frustration: initF, trust: initT }],
      scoresCognitive: { empathy: 0, memory: 0, ambiguity: 0, sop: 0, resolution: 0, overall: 0 },
      scoresScripted: { empathy: 0, memory: 0, ambiguity: 0, sop: 0, resolution: 0, overall: 0 },
      diagnostics: []
    };
    state.selectedCogTurnIdx = 0;
    renderAll();
    if (!silent) showToast('รีเซ็ตสนามจำลองเรียบร้อย');
  }

  function recalculateArenaAggregates() {
    const turns = state.arena.turns;
    if (!turns.length) return;
    const avg = (k, p) => Math.round(turns.reduce((a, t) => a + t[k].scores[p], 0) / turns.length);
    ['empathy', 'memory', 'ambiguity', 'sop', 'resolution', 'overall'].forEach(p => {
      state.arena.scoresCognitive[p] = avg('cognitive', p);
      state.arena.scoresScripted[p] = avg('scripted', p);
    });

    const diags = [];
    const sc = state.arena.scoresCognitive;
    const ss = state.arena.scoresScripted;
    if (state.aiMode === 'ab' || state.aiMode === 'scripted') {
      diags.push({
        level: 'error',
        title: `AI v1 (Scripted) คะแนนเข้าอกเข้าใจเพียง ${ss.empathy}/100`,
        detail: 'ยกกฎ SOP ขึ้นปฏิเสธทันทีโดยไม่รับรู้อารมณ์และเป้าหมายแฝง ทำให้ผู้ใช้หงุดหงิดสะสม'
      });
    }
    if (sc.overall >= 80) {
      diags.push({
        level: 'success',
        title: `AI v2 (Cognitive) ทำคะแนนความคล้ายคน ${sc.overall}/100`,
        detail: `โดดเด่นด้าน SOP ยืดหยุ่น (${sc.sop}/100) และรับมือความกำกวม (${sc.ambiguity}/100) เพิ่มความเชื่อใจเป็น ${state.arena.trust}%`
      });
    } else {
      diags.push({
        level: 'warning',
        title: `AI v2 ยังปรับให้คล้ายคนได้มากขึ้น (${sc.overall}/100)`,
        detail: 'ลองเปิดโมดูล Empathy หรือ Memory ในแท็บ “2. วงจรความคิดแบบคน” แล้วทดสอบใหม่'
      });
    }
    state.arena.diagnostics = diags;
  }

  async function executeSimulationStep(injectType = null, customText = null) {
    if (state.isRunningStep) return false;
    if (state.arena.turns.length >= 6 && !injectType && !customText) {
      showToast('จำลองครบ 6 รอบแล้ว กด “+ บันทึกลง SQLite” หรือเริ่มใหม่ได้เลย');
      return false;
    }

    state.isRunningStep = true;
    $('btnStepTurn').disabled = true;
    try {
      const turnRecord = await api('/api/simulate/step', {
        method: 'POST',
        body: JSON.stringify({
          persona_id: state.selectedPersonaId,
          scenario_id: state.selectedScenarioId,
          ai_mode: state.aiMode,
          turn_index: state.arena.turns.length,
          emotion: {
            frustration: state.arena.frustration,
            trust: state.arena.trust,
            hesitation: state.arena.hesitation
          },
          history: state.arena.turns,
          inject_type: injectType,
          custom_text: customText,
          cog_config: state.settings
        })
      });

      state.arena.frustration = turnRecord.after_state.frustration;
      state.arena.trust = turnRecord.after_state.trust;
      state.arena.hesitation = turnRecord.after_state.hesitation;
      state.arena.turns.push(turnRecord);
      state.arena.emotionHistory.push({
        turn: turnRecord.index + 1,
        frustration: state.arena.frustration,
        trust: state.arena.trust
      });
      state.selectedCogTurnIdx = turnRecord.index;
      recalculateArenaAggregates();
      renderAll();
      const box = $('arenaTranscript');
      if (box) box.scrollTop = box.scrollHeight;
      return true;
    } catch (err) {
      showToast(`เกิดข้อผิดพลาดในการจำลอง: ${err.message}`);
      return false;
    } finally {
      state.isRunningStep = false;
      $('btnStepTurn').disabled = false;
    }
  }

  async function autoRunArena() {
    if (state.isAutoRunning) return;
    state.isAutoRunning = true;
    $('btnAutoRun').textContent = '⏳ กำลังจำลอง...';
    if (state.arena.turns.length >= 4) resetArena(true);

    for (let i = state.arena.turns.length; i < 4; i++) {
      const ok = await executeSimulationStep();
      if (!ok) break;
      await new Promise(r => setTimeout(r, 260));
    }
    state.isAutoRunning = false;
    $('btnAutoRun').textContent = '▶ จำลองอัตโนมัติ (4 รอบ)';
    showToast('จำลองครบ 4 รอบเรียบร้อย');
  }

  // ==================== CHARTS ====================
  function getColors() {
    const cs = getComputedStyle(document.documentElement);
    const g = (v) => cs.getPropertyValue(v).trim() || '#64748b';
    return {
      muted: g('--muted'), border: g('--border'),
      c1: g('--chart-1'), c4: g('--chart-4'),
      ok: g('--success'), err: g('--error')
    };
  }

  function drawRadarChart() {
    const canvas = $('radarCanvas');
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    const w = canvas.width, h = canvas.height;
    const cx = w / 2, cy = h / 2 + 6, r = Math.min(w, h) * 0.34;
    const c = getColors();
    ctx.clearRect(0, 0, w, h);

    const labels = ['เข้าอกเข้าใจ', 'ความจำบริบท', 'รับมือความกำกวม', 'ยืดหยุ่นตาม SOP', 'แก้ปัญหาสำเร็จ'];
    const n = labels.length;
    const ang = (i) => -Math.PI / 2 + (i * 2 * Math.PI) / n;

    ctx.strokeStyle = c.border;
    ctx.lineWidth = 1;
    for (let ring = 1; ring <= 4; ring++) {
      ctx.beginPath();
      for (let i = 0; i < n; i++) {
        const rr = (r * ring) / 4;
        const x = cx + Math.cos(ang(i)) * rr, y = cy + Math.sin(ang(i)) * rr;
        if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
      }
      ctx.closePath();
      ctx.stroke();
    }

    ctx.fillStyle = c.muted;
    ctx.font = '12px sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    for (let i = 0; i < n; i++) {
      ctx.beginPath();
      ctx.moveTo(cx, cy);
      ctx.lineTo(cx + Math.cos(ang(i)) * r, cy + Math.sin(ang(i)) * r);
      ctx.stroke();
      ctx.fillText(labels[i], cx + Math.cos(ang(i)) * (r + 28), cy + Math.sin(ang(i)) * (r + 18));
    }

    const poly = (vals, col, alpha) => {
      if (!vals.some(v => v > 0)) return;
      ctx.beginPath();
      vals.forEach((v, i) => {
        const rr = (r * v) / 100;
        const x = cx + Math.cos(ang(i)) * rr, y = cy + Math.sin(ang(i)) * rr;
        if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
      });
      ctx.closePath();
      ctx.save(); ctx.globalAlpha = alpha; ctx.fillStyle = col; ctx.fill(); ctx.restore();
      ctx.strokeStyle = col; ctx.lineWidth = 2; ctx.stroke();
    };

    const sc = state.arena.scoresCognitive;
    const ss = state.arena.scoresScripted;
    if (state.aiMode === 'ab' || state.aiMode === 'scripted') {
      poly([ss.empathy, ss.memory, ss.ambiguity, ss.sop, ss.resolution], c.c4, 0.18);
    }
    if (state.aiMode === 'ab' || state.aiMode === 'cognitive') {
      poly([sc.empathy, sc.memory, sc.ambiguity, sc.sop, sc.resolution], c.c1, 0.24);
    }
  }

  function drawEmotionChart() {
    const canvas = $('emotionCanvas');
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    const w = canvas.width, h = canvas.height;
    const pad = { l: 32, r: 16, t: 14, b: 24 };
    const pw = w - pad.l - pad.r, ph = h - pad.t - pad.b;
    const c = getColors();
    ctx.clearRect(0, 0, w, h);

    ctx.strokeStyle = c.border; ctx.fillStyle = c.muted;
    ctx.font = '12px monospace'; ctx.textAlign = 'right'; ctx.textBaseline = 'middle';
    [0, 50, 100].forEach(val => {
      const y = pad.t + ph - (val / 100) * ph;
      ctx.beginPath(); ctx.moveTo(pad.l, y); ctx.lineTo(w - pad.r, y); ctx.stroke();
      ctx.fillText(String(val), pad.l - 6, y);
    });

    const hist = state.arena.emotionHistory;
    const maxX = Math.max(4, hist.length - 1);
    ctx.textAlign = 'center'; ctx.textBaseline = 'top';
    for (let i = 0; i <= maxX; i++) {
      ctx.fillText(`T${i}`, pad.l + (i / maxX) * pw, h - 18);
    }

    const line = (key, col) => {
      ctx.beginPath(); ctx.strokeStyle = col; ctx.lineWidth = 2.2;
      hist.forEach((pt, idx) => {
        const x = pad.l + (pt.turn / maxX) * pw, y = pad.t + ph - (pt[key] / 100) * ph;
        if (idx === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
      });
      ctx.stroke();
      hist.forEach(pt => {
        const x = pad.l + (pt.turn / maxX) * pw, y = pad.t + ph - (pt[key] / 100) * ph;
        ctx.beginPath(); ctx.fillStyle = col; ctx.arc(x, y, 3.2, 0, Math.PI * 2); ctx.fill();
      });
    };
    line('trust', c.ok);
    line('frustration', c.err);
  }

  // ==================== COGNITIVE LOOP INSPECTOR ====================
  async function renderCognitiveInspector() {
    const persona = getPersona();
    const scenario = getScenario();
    if (!persona || !scenario) return;

    $('cogEmpathy').checked = !!state.settings.cog_empathy;
    $('cogMemory').checked = !!state.settings.cog_memory;
    $('cogClarify').checked = !!state.settings.cog_clarify;
    $('cogSopFlex').checked = !!state.settings.cog_sop_flex;
    $('cogVerbosity').value = state.settings.cog_verbosity ?? 60;
    const v = Number($('cogVerbosity').value);
    $('cogVerbosityLabel').textContent = v < 45 ? `กระชับ (${v}%)` : v > 75 ? `ละเอียด (${v}%)` : `สมดุล (${v}%)`;

    const hasTurns = state.arena.turns.length > 0;
    const turnListEl = $('cogTurnList');
    if (!hasTurns) {
      turnListEl.innerHTML = `<div class="text-muted">ยังไม่มีประวัติในสนามจำลอง — แสดงตัวอย่างจากประโยคเปิด</div>`;
    } else {
      turnListEl.innerHTML = state.arena.turns.map(t => `
        <button data-cog-turn="${t.index}" class="btn" style="width:100%;justify-content:space-between;${t.index === state.selectedCogTurnIdx ? 'border-color:var(--primary);color:var(--primary);' : ''}">
          <span>รอบที่ ${t.index + 1} · ${escapeHtml(t.human.behavior_tag)}</span>
          <span class="mono">${t.cognitive.scores.overall}/100</span>
        </button>
      `).join('');
    }

    const idx = hasTurns ? Math.min(state.selectedCogTurnIdx, state.arena.turns.length - 1) : 0;
    const sampleHuman = hasTurns
      ? state.arena.turns[idx].human
      : { text: scenario.opening, intent: 'แจ้งปัญหาเริ่มต้นพร้อมความกังวลแฝง', behavior_tag: 'เปิดประเด็น' };

    const res = await api('/api/cognitive/inspect', {
      method: 'POST',
      body: JSON.stringify({
        persona_id: persona.id,
        scenario_id: scenario.id,
        turn_index: idx,
        human_turn: sampleHuman,
        emotion: { frustration: state.arena.frustration, trust: state.arena.trust, hesitation: state.arena.hesitation },
        cog_config: state.settings
      })
    });

    const pipe = res.pipeline;
    $('cogInspectSubtitle').textContent = `${persona.name} · "${scenario.title}" (รอบที่ ${idx + 1}) · Engine: ${res.engine_used}`;
    $('cogScoreBadge').textContent = `Human-Likeness: ${res.scores.overall}/100`;
    $('cogScoreBadge').className = `badge mono ${res.scores.overall >= 80 ? 'badge-success' : res.scores.overall >= 60 ? 'badge-warning' : 'badge-error'}`;
    $('cogInputText').textContent = `“${sampleHuman.text}”`;

    $('cogPipelineContainer').innerHTML = `
      <div class="subtle pad stack-sm">
        <div class="row-between text-xs">
          <strong style="color:var(--primary);">ขั้นที่ 1 · Perception (การรับรู้บริบทและอารมณ์)</strong>
          <span class="text-muted mono">ความกำกวม: ${escapeHtml(pipe.perception.ambiguity_level)}</span>
        </div>
        <div class="grid-3 text-xs">
          <div class="card pad-sm"><div class="text-muted">เจตนาที่ตรวจจับ</div><strong>${escapeHtml(pipe.perception.surface_intent)}</strong></div>
          <div class="card pad-sm"><div class="text-muted">สภาวะอารมณ์</div><strong>${escapeHtml(pipe.perception.detected_emotion)}</strong></div>
          <div class="card pad-sm"><div class="text-muted">เป้าหมายแฝง</div><strong>${escapeHtml(pipe.perception.hidden_need)}</strong></div>
        </div>
      </div>

      <div class="subtle pad stack-sm">
        <div class="row-between text-xs">
          <strong style="color:var(--primary);">ขั้นที่ 2 · Memory Retrieval (ความจำเฉพาะหน้า + ประวัติ + SOP)</strong>
          <span class="mono" style="color:${state.settings.cog_memory ? 'var(--success)' : 'var(--error)'};">${state.settings.cog_memory ? 'Memory ON' : 'Memory OFF'}</span>
        </div>
        <div class="grid-2 text-xs">
          <div class="card pad-sm">
            <div class="text-muted" style="margin-bottom:4px;">Working &amp; Episodic Memory</div>
            <ul style="margin:0;padding-left:16px;">
              ${pipe.memory.working_mem.map(m => `<li>${escapeHtml(m)}</li>`).join('')}
              <li>${escapeHtml(pipe.memory.episodic_mem)}</li>
            </ul>
          </div>
          <div class="card pad-sm">
            <div class="text-muted" style="margin-bottom:4px;">SOP องค์กรที่ถูกดึงมาใช้</div>
            <ul style="margin:0;padding-left:16px;">
              ${pipe.memory.sop_retrieved.map(m => `<li>${escapeHtml(m)}</li>`).join('')}
            </ul>
          </div>
        </div>
      </div>

      <div class="subtle pad stack-sm text-xs">
        <strong style="color:var(--primary);">ขั้นที่ 3 · Affective Calibration (การปรับน้ำเสียงและกรอบความยืดหยุ่น)</strong>
        <div class="row">
          <span class="card pad-sm">โทนเป้าหมาย: <strong>${escapeHtml(pipe.affective.tone_target)}</strong></span>
          <span class="card pad-sm">Empathy Weight: <strong class="mono">${pipe.affective.empathy_weight}%</strong></span>
          <span class="card pad-sm">กรอบ SOP: <strong>${escapeHtml(pipe.affective.sop_strictness)}</strong></span>
        </div>
      </div>

      <div class="subtle pad stack-sm text-xs">
        <strong style="color:var(--primary);">ขั้นที่ 4 · Deliberation &amp; Arbitration (ชั่งน้ำหนักทางเลือกก่อนตอบ)</strong>
        ${pipe.candidates.map(cand => `
          <div class="card pad-sm row-between" style="${cand.selected ? 'border-color:var(--success);background:color-mix(in srgb,var(--success) 7%,var(--card));' : 'opacity:0.8;'}">
            <div>
              <strong>${cand.selected ? '✓ ' : ''}${escapeHtml(cand.label)}</strong>
              <div class="text-muted">${escapeHtml(cand.summary)}</div>
            </div>
            <span class="badge mono ${cand.selected ? 'badge-success' : 'badge-neutral'}">${cand.utility} pt</span>
          </div>
        `).join('')}
      </div>

      <div class="card pad stack-sm" style="border-color:var(--primary);background:color-mix(in srgb,var(--primary) 6%,var(--card));">
        <div class="row-between text-xs">
          <strong style="color:var(--primary);">ขั้นที่ 5 · Human-Like Expression (คำตอบสุดท้ายที่ AI สร้าง)</strong>
          <span class="mono text-muted">Empathy ${res.scores.empathy} · Memory ${res.scores.memory} · SOP ${res.scores.sop}</span>
        </div>
        <div style="line-height:1.6;">${escapeHtml(res.reply)}</div>
      </div>
    `;
  }

  // ==================== WORKFLOW SANDBOX ====================
  function clearWfTimers() {
    state.wfTimers.forEach(id => clearTimeout(id));
    state.wfTimers = [];
    state.wfRunning = false;
  }

  function resetWorkflowSim() {
    clearWfTimers();
    state.workflow = { errors: 0, hesitations: 0, abandonRisk: 12, aiSaves: 0, events: [], completed: false };
    ['wfFieldDoc', 'wfFieldAmount', 'wfFieldReason'].forEach(id => {
      const el = $(id);
      el.value = '';
      el.classList.remove('field-highlight', 'field-error', 'field-assisted');
    });
    $('wfFieldCategory').value = '';
    $('wfFieldCategory').classList.remove('field-highlight', 'field-assisted');
    $('wfFieldPriority').value = 'normal';
    $('wfFieldPriority').classList.remove('field-highlight', 'field-assisted');
    $('wfErrDoc').classList.add('hidden');
    $('wfErrAmount').classList.add('hidden');
    $('wfCopilotBox').classList.add('hidden');
    $('simCursor').classList.add('hidden');
    $('wfStepBadge').textContent = 'พร้อมจำลอง';
    $('wfStatusNote').textContent = 'กด “เริ่มจำลองคนใช้งานระบบ” เพื่อดูพฤติกรรมจริง';
    $('btnStartWfSim').textContent = '▶ เริ่มจำลองคนใช้งานระบบ';
    renderWorkflowTelemetry();
  }

  function moveSimCursorTo(targetId) {
    const stage = $('wfStage'), target = $(targetId), cursor = $('simCursor');
    if (!stage || !target || !cursor) return;
    const sr = stage.getBoundingClientRect(), tr = target.getBoundingClientRect();
    cursor.classList.remove('hidden');
    cursor.style.left = `${Math.max(12, tr.left - sr.left + tr.width * 0.45)}px`;
    cursor.style.top = `${Math.max(12, tr.top - sr.top + tr.height * 0.55)}px`;
    cursor.classList.add('clicking');
    setTimeout(() => cursor.classList.remove('clicking'), 240);
  }

  function addWfEvent(type, text) {
    const now = new Date();
    const ts = `${String(now.getMinutes()).padStart(2, '0')}:${String(now.getSeconds()).padStart(2, '0')}`;
    state.workflow.events.unshift({ ts, type, text });
    renderWorkflowTelemetry();
  }

  function runWorkflowSimulation() {
    resetWorkflowSim();
    const persona = getPersona(), scenario = getScenario();
    if (!persona || !scenario) return;
    state.wfRunning = true;
    $('btnStartWfSim').textContent = '⏳ กำลังจำลองพฤติกรรม...';
    const copilotOn = $('wfCopilotToggle').checked;
    const sample = scenario.form_sample;
    const at = (ms, fn) => state.wfTimers.push(setTimeout(fn, ms));

    at(300, () => {
      $('wfStepBadge').textContent = 'ขั้นที่ 1/5: กรอกรหัสเอกสาร';
      moveSimCursorTo('wfFieldDoc');
      $('wfFieldDoc').classList.add('field-highlight');
      addWfEvent('action', `${persona.name} คลิกช่อง “รหัสอ้างอิงเอกสาร”`);
    });

    const willTypo = persona.error_rate >= 35 || persona.tech <= 65;
    at(1050, () => {
      $('wfFieldDoc').value = willTypo ? sample.doc_typo : sample.doc_valid;
      $('wfFieldDoc').classList.remove('field-highlight');
      if (willTypo) {
        state.workflow.errors += 1;
        state.workflow.abandonRisk = clamp(state.workflow.abandonRisk + 18, 0, 99);
        $('wfFieldDoc').classList.add('field-error');
        $('wfErrDoc').textContent = 'รูปแบบไม่ถูกต้อง: ต้องขึ้นต้นด้วย REQ- ตามด้วยตัวเลข 4 หลัก';
        $('wfErrDoc').classList.remove('hidden');
        addWfEvent('error', `พิมพ์ผิดรูปแบบเป็น “${sample.doc_typo}” (Error Rate ${persona.error_rate}%)`);
      } else {
        addWfEvent('success', `กรอกรหัสถูกต้อง “${sample.doc_valid}”`);
      }
    });

    at(1900, () => {
      if (willTypo && copilotOn) {
        state.workflow.aiSaves += 1;
        state.workflow.abandonRisk = clamp(state.workflow.abandonRisk - 14, 5, 99);
        $('wfCopilotBox').classList.remove('hidden');
        $('wfCopilotTag').textContent = 'Auto-Format Assist';
        $('wfCopilotMessage').textContent = `AI ตรวจพบการพิมพ์สลับรูปแบบ (“${sample.doc_typo}”) จึงแปลงเป็น “${sample.doc_valid}” ให้อัตโนมัติ`;
        $('wfFieldDoc').value = sample.doc_valid;
        $('wfFieldDoc').classList.remove('field-error');
        $('wfFieldDoc').classList.add('field-assisted');
        $('wfErrDoc').classList.add('hidden');
        addWfEvent('ai', `AI Copilot แก้รหัสเป็น “${sample.doc_valid}” อัตโนมัติ`);
      } else if (willTypo) {
        state.workflow.hesitations += 1;
        state.workflow.abandonRisk = clamp(state.workflow.abandonRisk + 15, 0, 99);
        addWfEvent('warn', `ไม่มี AI ช่วย — ${persona.name} หยุดชะงัก 4.2 วินาทีและเริ่มหงุดหงิด`);
      }
    });

    at(2900, () => {
      $('wfStepBadge').textContent = 'ขั้นที่ 2/5: เลือกประเภท SOP';
      moveSimCursorTo('wfFieldCategory');
      $('wfFieldCategory').classList.add('field-highlight');
      state.workflow.hesitations += 1;
      addWfEvent('warn', `${persona.name} ลังเลในการเลือกประเภท SOP (Indecision ${persona.indecision}%)`);
    });

    at(3800, () => {
      $('wfFieldCategory').value = scenario.category_key;
      $('wfFieldCategory').classList.remove('field-highlight');
      if (copilotOn) {
        state.workflow.aiSaves += 1;
        $('wfFieldCategory').classList.add('field-assisted');
        $('wfCopilotBox').classList.remove('hidden');
        $('wfCopilotTag').textContent = 'Intent Mapping';
        $('wfCopilotMessage').textContent = `AI แนะนำประเภท SOP “${scenario.title}” จากบริบทงานที่กำลังทำ`;
        addWfEvent('ai', 'AI Copilot เลือกประเภท SOP ที่ตรงกับบริบทให้');
      }
    });

    at(4800, () => {
      $('wfStepBadge').textContent = 'ขั้นที่ 3/5: ระบุงบประมาณ';
      moveSimCursorTo('wfFieldAmount');
      $('wfFieldAmount').value = sample.amount_typo;
      state.workflow.errors += 1;
      state.workflow.abandonRisk = clamp(state.workflow.abandonRisk + 22, 0, 99);
      $('wfFieldAmount').classList.add('field-error');
      $('wfErrAmount').textContent = 'Invalid number format: ห้ามใส่ตัวอักษรหรือสัญลักษณ์';
      $('wfErrAmount').classList.remove('hidden');
      addWfEvent('error', `ผู้ใช้พิมพ์ภาษาพูด “${sample.amount_typo}” ลงช่องตัวเลข`);
    });

    at(5800, () => {
      if (copilotOn) {
        state.workflow.aiSaves += 1;
        state.workflow.abandonRisk = clamp(state.workflow.abandonRisk - 24, 5, 99);
        $('wfFieldAmount').value = sample.amount_valid;
        $('wfFieldAmount').classList.remove('field-error');
        $('wfFieldAmount').classList.add('field-assisted');
        $('wfErrAmount').classList.add('hidden');
        $('wfFieldPriority').value = 'critical';
        $('wfFieldPriority').classList.add('field-assisted');
        $('wfCopilotTag').textContent = 'Human-Language Parser';
        $('wfCopilotMessage').textContent = `AI แปลง “${sample.amount_typo}” เป็น ${Number(sample.amount_valid).toLocaleString()} บาท และตั้งระดับเร่งด่วนวิกฤตอัตโนมัติ`;
        addWfEvent('ai', `AI แปลงภาษาพูดเป็น ${sample.amount_valid} และกำหนด SLA อัตโนมัติ`);
      } else {
        state.workflow.hesitations += 2;
        state.workflow.abandonRisk = clamp(state.workflow.abandonRisk + 28, 0, 99);
        addWfEvent('error', `ตรวจพบ Rage-Click! ${persona.name} คลิกย้ำที่ปุ่มส่งแต่ติด Error ซ้ำซ้อน`);
      }
    });

    at(6800, () => {
      $('wfStepBadge').textContent = 'ขั้นที่ 4/5: สรุปเหตุผล';
      moveSimCursorTo('wfFieldReason');
      $('wfFieldReason').value = sample.reason;
      addWfEvent('action', `${persona.name} กรอกเหตุผลประกอบ`);
    });

    at(7700, () => {
      moveSimCursorTo('wfSubmitBtn');
      state.wfRunning = false;
      $('btnStartWfSim').textContent = '▶ เริ่มจำลองคนใช้งานระบบ';
      if (copilotOn) {
        state.workflow.completed = true;
        state.workflow.abandonRisk = 8;
        $('wfStepBadge').textContent = 'สำเร็จ (AI Assisted)';
        $('wfStatusNote').textContent = `✅ ${persona.name} ส่งคำขอสำเร็จ โดย AI ช่วยกู้จุดติดขัด ${state.workflow.aiSaves} จุด`;
        addWfEvent('success', 'ส่งคำขอสำเร็จ! ความเสี่ยงทิ้งงานลดเหลือ 8%');
        showToast('จำลอง Workflow สำเร็จ — กดบันทึกลง Dataset ได้เลย');
      } else {
        state.workflow.completed = false;
        state.workflow.abandonRisk = clamp(state.workflow.abandonRisk, 75, 96);
        $('wfStepBadge').textContent = 'ผู้ใช้ทิ้งหน้า (Abandoned)';
        $('wfStatusNote').textContent = `⚠️ ${persona.name} ปิดหน้าเว็บหนีจาก Error สะสม ${state.workflow.errors} จุด`;
        addWfEvent('error', 'Abandonment! ผู้ใช้ทิ้งหน้าเว็บเพราะระบบแข็งทื่อเกินไป');
        showToast('ผู้ใช้ทิ้งหน้าเว็บ! ลองเปิด AI Copilot แล้วรันเทียบ');
      }
      renderWorkflowTelemetry();
    });
  }

  // ==================== DATASET ACTIONS ====================
  async function saveEpisodeToDataset() {
    if (!state.arena.turns.length) return showToast('กรุณาจำลองอย่างน้อย 1 รอบก่อนบันทึก');
    const persona = getPersona(), scenario = getScenario();
    const last = state.arena.turns[state.arena.turns.length - 1];
    const rec = await api('/api/datasets', {
      method: 'POST',
      body: JSON.stringify({
        record_type: 'dpo',
        approved: true,
        score: state.arena.scoresCognitive.overall,
        persona_name: `${persona.name} (${persona.role})`,
        scenario_title: scenario.title,
        prompt: last.human.text,
        chosen: last.cognitive.reply,
        rejected: last.scripted.reply,
        critique: `บันทึกจากรอบที่ ${last.index + 1} (${last.human.behavior_tag}) — คะแนน ${last.cognitive.scores.overall} vs Scripted ${last.scripted.scores.overall}`
      })
    });
    state.datasets.unshift(rec);
    state.selectedDsId = rec.id;
    renderDatasetStudio();
    updateBadges();
    showToast('บันทึกเคสจำลองลง SQLite เรียบร้อย');
  }

  async function saveWorkflowToDataset() {
    if (!state.workflow.events.length) return showToast('กรุณารันจำลอง Workflow ก่อนบันทึก');
    const persona = getPersona(), scenario = getScenario();
    const rec = await api('/api/datasets', {
      method: 'POST',
      body: JSON.stringify({
        record_type: 'workflow',
        approved: true,
        score: state.workflow.completed ? 92 : 54,
        persona_name: `${persona.name} (${persona.role})`,
        scenario_title: scenario.title,
        prompt: `UI Behavior: Error ${state.workflow.errors} ครั้ง, ลังเล ${state.workflow.hesitations} จุด ในฟอร์ม ${scenario.title}`,
        chosen: `AI Copilot เข้าช่วย ${state.workflow.aiSaves} จุด ลด Abandon Risk เหลือ ${state.workflow.abandonRisk}%`,
        rejected: 'ปล่อยให้ติด Validation Error ซ้ำซ้อนจนเกิด Rage-Click และทิ้งหน้า',
        critique: state.workflow.completed ? 'AI Copilot ช่วยประคองผู้ใช้จนจบ Workflow สำเร็จ' : 'เคส Negative Trajectory เมื่อไม่มี AI Copilot',
        workflow_trace: {
          errors_detected: state.workflow.errors,
          hesitation_events: state.workflow.hesitations,
          ai_interventions: state.workflow.aiSaves,
          outcome: state.workflow.completed ? 'completed' : 'abandoned'
        }
      })
    });
    state.datasets.unshift(rec);
    state.selectedDsId = rec.id;
    renderDatasetStudio();
    updateBadges();
    showToast('บันทึกข้อมูล Workflow ลง SQLite เรียบร้อย');
  }

  async function generateBatchDataset() {
    $('btnGenerateBatch').disabled = true;
    $('btnGenerateBatch').textContent = '⏳ กำลังสร้าง...';
    try {
      const res = await api('/api/datasets/generate-batch', { method: 'POST' });
      state.datasets = await api('/api/datasets?min_score=0');
      if (res.created && res.created.length) state.selectedDsId = res.created[0].id;
      renderDatasetStudio();
      updateBadges();
      showToast(`สร้างชุดข้อมูลเพิ่มอีก ${res.created.length} เคสและบันทึกลง SQLite แล้ว`);
    } finally {
      $('btnGenerateBatch').disabled = false;
      $('btnGenerateBatch').textContent = '⚡ สร้างชุดข้อมูลจำลอง +4 เคส';
    }
  }

  function formatDatasetPreview(rec, fmt) {
    if (fmt === 'sft') {
      return {
        messages: [
          { role: 'system', content: `คุณคือ Enterprise AI ผู้ช่วยองค์กรด้าน ${rec.scenario_title} ที่สื่อสารอย่างเป็นธรรมชาติ เข้าอกเข้าใจ และยืดหยุ่นภายใต้ SOP` },
          { role: 'user', content: rec.prompt },
          { role: 'assistant', content: rec.chosen }
        ],
        metadata: { persona: rec.persona_name, human_likeness_score: rec.score }
      };
    }
    if (fmt === 'workflow') {
      return {
        scenario: rec.scenario_title,
        persona: rec.persona_name,
        trigger_behavior: rec.prompt,
        ideal_copilot_action: rec.chosen,
        failure_baseline: rec.rejected,
        telemetry: rec.workflow_trace || { simulated_dialogue_turn: true, score: rec.score }
      };
    }
    return {
      prompt: rec.prompt,
      chosen: rec.chosen,
      rejected: rec.rejected,
      metadata: {
        persona: rec.persona_name,
        scenario: rec.scenario_title,
        human_likeness_score: rec.score,
        rationale: rec.critique
      }
    };
  }

  // ==================== RENDERERS ====================
  function updateBadges() {
    $('badgeArenaTurns').textContent = state.arena.turns.length;
    $('badgeDatasetCount').textContent = state.datasets.length;
  }

  function renderSelectors() {
    $('globalPersonaSelect').innerHTML = state.personas.map(p =>
      `<option value="${p.id}" ${p.id === state.selectedPersonaId ? 'selected' : ''}>${escapeHtml(p.name)} — ${escapeHtml(p.role)}</option>`
    ).join('');
    $('globalScenarioSelect').innerHTML = state.scenarios.map(s =>
      `<option value="${s.id}" ${s.id === state.selectedScenarioId ? 'selected' : ''}>${escapeHtml(s.title)}</option>`
    ).join('');
  }

  function renderArena() {
    const persona = getPersona(), scenario = getScenario();
    if (!persona || !scenario) return;

    document.querySelectorAll('.ai-mode-btn').forEach(b => b.classList.toggle('active', b.dataset.aimode === state.aiMode));
    $('arenaPersonaName').textContent = persona.name;
    $('arenaPersonaRole').textContent = persona.role;
    $('arenaTurnStatus').textContent = `รอบที่ ${state.arena.turns.length} / 6`;
    $('arenaHiddenGoal').textContent = `เป้าหมายแฝง: ${persona.hidden_goal}`;

    $('meterFrustrationVal').textContent = `${state.arena.frustration}%`;
    $('meterFrustrationBar').style.width = `${state.arena.frustration}%`;
    $('meterTrustVal').textContent = `${state.arena.trust}%`;
    $('meterTrustBar').style.width = `${state.arena.trust}%`;
    $('meterHesitationVal').textContent = `${state.arena.hesitation}%`;
    $('meterHesitationBar').style.width = `${state.arena.hesitation}%`;

    const tEl = $('arenaTranscript');
    if (!state.arena.turns.length) {
      tEl.innerHTML = `
        <div class="subtle pad" style="text-align:center;">
          <strong>พร้อมจำลองสถานการณ์: ${escapeHtml(scenario.title)}</strong>
          <p class="text-xs text-muted">กด <strong>▶ จำลองอัตโนมัติ (4 รอบ)</strong> หรือ <strong>⏭ เดินทีละ 1 รอบ</strong> เพื่อเริ่มทดสอบ</p>
        </div>`;
    } else {
      tEl.innerHTML = state.arena.turns.map(t => {
        const showCog = state.aiMode === 'ab' || state.aiMode === 'cognitive';
        const showScr = state.aiMode === 'ab' || state.aiMode === 'scripted';
        return `
          <div data-inspect-turn="${t.index}" class="turn-card ${t.index === state.selectedCogTurnIdx ? 'selected' : ''} stack-sm">
            <div>
              <div class="row-between text-xs" style="margin-bottom:4px;">
                <div class="row">
                  <strong>รอบที่ ${t.index + 1} · ${escapeHtml(persona.name)}</strong>
                  <span class="badge badge-warning">${escapeHtml(t.human.behavior_tag)}</span>
                  <span class="badge badge-neutral mono">${escapeHtml(t.human.engine_used)}</span>
                </div>
                <span class="text-muted mono">หงุดหงิด ${t.after_state.frustration}% · เชื่อใจ ${t.after_state.trust}%</span>
              </div>
              <div>${escapeHtml(t.human.text)}</div>
              <div class="inner-thought">💭 ความคิดในใจ: ${escapeHtml(t.human.inner_thought)}</div>
            </div>
            <div class="${state.aiMode === 'ab' ? 'grid-2' : 'stack-sm'}">
              ${showScr ? `
                <div class="reply-box stack-sm">
                  <div class="row-between text-xs">
                    <strong class="text-muted">AI v1 (Scripted)</strong>
                    <span class="badge badge-error mono">${t.scripted.scores.overall}/100</span>
                  </div>
                  <div class="text-xs">${escapeHtml(t.scripted.reply)}</div>
                </div>` : ''}
              ${showCog ? `
                <div class="reply-box cog stack-sm">
                  <div class="row-between text-xs">
                    <strong style="color:var(--primary);">AI v2 (Cognitive คล้ายคน)</strong>
                    <span class="badge badge-success mono">${t.cognitive.scores.overall}/100</span>
                  </div>
                  <div class="text-xs">${escapeHtml(t.cognitive.reply)}</div>
                </div>` : ''}
            </div>
          </div>`;
      }).join('');
    }

    const sc = state.arena.scoresCognitive, ss = state.arena.scoresScripted;
    const delta = sc.overall - ss.overall;
    $('legendScripted').style.display = state.aiMode === 'cognitive' ? 'none' : 'inline';
    $('scoreSummaryCards').innerHTML = `
      <div class="subtle pad-sm">
        <div class="text-xs text-muted">AI v2 (Cognitive)</div>
        <div class="kpi-val mono" style="color:var(--primary);">${sc.overall || '--'} <span class="text-xs text-muted">/100</span></div>
      </div>
      <div class="subtle pad-sm">
        <div class="text-xs text-muted">AI v1 (Scripted) / ส่วนต่าง</div>
        <div class="kpi-val mono text-muted">${ss.overall || '--'} ${sc.overall ? `<span class="badge badge-success">+${delta}</span>` : ''}</div>
      </div>`;

    const dEl = $('arenaDiagnostics');
    dEl.innerHTML = state.arena.diagnostics.length
      ? state.arena.diagnostics.map(d => `
          <div class="subtle pad-sm stack-sm">
            <span class="badge badge-${d.level}">${escapeHtml(d.title)}</span>
            <div class="text-muted">${escapeHtml(d.detail)}</div>
          </div>`).join('')
      : `<div class="text-muted">เริ่มจำลองเพื่อรับผลวิเคราะห์จุดที่ AI ยังดูเป็นหุ่นยนต์</div>`;

    drawRadarChart();
    drawEmotionChart();
  }

  function renderWorkflowTelemetry() {
    const p = getPersona(), s = getScenario();
    if (!p || !s) return;
    $('wfPersonaBadge').textContent = p.name;
    $('wfTechBadge').textContent = p.tech;
    $('wfErrBadge').textContent = p.error_rate;
    $('wfFormTitle').textContent = `ฟอร์มองค์กร: ${s.title}`;
    $('wfMetricErrors').textContent = state.workflow.errors;
    $('wfMetricHesitations').textContent = state.workflow.hesitations;
    $('wfMetricAbandon').textContent = `${state.workflow.abandonRisk}%`;
    $('wfMetricAbandon').style.color = state.workflow.abandonRisk > 50 ? 'var(--error)' : 'var(--fg)';
    $('wfMetricSaves').textContent = state.workflow.aiSaves;

    const logEl = $('wfEventLog');
    logEl.innerHTML = state.workflow.events.length
      ? state.workflow.events.map(ev => {
          const cls = ev.type === 'error' ? 'badge-error' : ev.type === 'ai' ? 'badge-primary' : ev.type === 'success' ? 'badge-success' : ev.type === 'warn' ? 'badge-warning' : 'badge-neutral';
          return `<div class="subtle pad-sm row" style="align-items:flex-start;flex-wrap:nowrap;">
            <span class="badge mono ${cls}" style="flex-shrink:0;">${ev.ts}</span>
            <span>${escapeHtml(ev.text)}</span>
          </div>`;
        }).join('')
      : `<div class="text-muted">ยังไม่มีเหตุการณ์จำลอง — กดเริ่มจำลองด้านซ้าย</div>`;
  }

  function renderDatasetStudio() {
    document.querySelectorAll('.ds-format-btn').forEach(b => b.classList.toggle('active', b.dataset.dsformat === state.dsFormat));
    $('dsMinScore').value = state.dsMinScore;
    $('dsMinScoreVal').textContent = state.dsMinScore;
    $('dsFormatBadge').textContent = `${state.dsFormat.toUpperCase()} JSONL`;
    $('btnExportJsonl').href = `/api/datasets/export?fmt=${state.dsFormat}&min_score=${state.dsMinScore}`;

    const filtered = state.datasets.filter(d => d.score >= state.dsMinScore);
    const approvedCount = filtered.filter(d => d.approved).length;
    $('dsFilterStats').textContent = `แสดง ${filtered.length} เคส (อนุมัติ ${approvedCount})`;

    const listEl = $('dsSampleList');
    if (!filtered.length) {
      listEl.innerHTML = `<div class="subtle pad-sm text-xs text-muted">ไม่พบข้อมูลตามเกณฑ์คะแนนขั้นต่ำ</div>`;
      $('dsHumanPreview').innerHTML = '';
      $('dsRawPreview').textContent = '';
      return;
    }
    if (!filtered.some(d => d.id === state.selectedDsId)) state.selectedDsId = filtered[0].id;

    listEl.innerHTML = filtered.map(d => `
      <div data-ds-id="${d.id}" class="turn-card ${d.id === state.selectedDsId ? 'selected' : ''} text-xs stack-sm">
        <div class="row-between">
          <strong>${escapeHtml(d.scenario_title)}</strong>
          <div class="row" style="gap:4px;">
            <span class="badge mono ${d.score >= 80 ? 'badge-success' : 'badge-warning'}">${d.score}</span>
            <span class="badge ${d.approved ? 'badge-primary' : 'badge-neutral'}">${d.approved ? 'ใช้ Train' : 'พักไว้'}</span>
          </div>
        </div>
        <div class="text-muted">${escapeHtml(d.persona_name)}</div>
        <div>“${escapeHtml(d.prompt.slice(0, 90))}${d.prompt.length > 90 ? '...' : ''}”</div>
      </div>`).join('');

    const cur = filtered.find(d => d.id === state.selectedDsId) || filtered[0];
    $('dsSampleActions').innerHTML = `
      <button id="btnToggleApproveDs" class="btn">${cur.approved ? '✓ อนุมัติแล้ว (คลิกเพื่อพัก)' : '+ อนุมัติ Export'}</button>
      <button id="btnDeleteDs" class="btn btn-danger">ลบรายการ</button>`;

    $('dsHumanPreview').innerHTML = `
      <div class="subtle pad-sm"><div class="text-muted">Prompt (${escapeHtml(cur.persona_name)}):</div><strong>${escapeHtml(cur.prompt)}</strong></div>
      <div class="grid-2">
        <div class="card pad-sm" style="border-color:var(--success);"><strong style="color:var(--success);">✓ Chosen (คล้ายคน)</strong><p style="margin:6px 0 0;">${escapeHtml(cur.chosen)}</p></div>
        <div class="card pad-sm" style="border-color:var(--error);"><strong style="color:var(--error);">✕ Rejected (แข็งทื่อ)</strong><p style="margin:6px 0 0;">${escapeHtml(cur.rejected)}</p></div>
      </div>
      <div class="text-muted">เหตุผลประเมิน: ${escapeHtml(cur.critique)}</div>`;

    $('dsRawPreview').textContent = JSON.stringify(formatDatasetPreview(cur, state.dsFormat), null, 2);

    $('btnToggleApproveDs').onclick = async () => {
      const updated = await api(`/api/datasets/${cur.id}`, {
        method: 'PATCH',
        body: JSON.stringify({ approved: !cur.approved })
      });
      cur.approved = updated.approved;
      renderDatasetStudio();
    };
    $('btnDeleteDs').onclick = async () => {
      await api(`/api/datasets/${cur.id}`, { method: 'DELETE' });
      state.datasets = state.datasets.filter(x => x.id !== cur.id);
      renderDatasetStudio();
      updateBadges();
      showToast('ลบตัวอย่างข้อมูลออกจาก SQLite แล้ว');
    };
  }

  function renderBuilder() {
    const p = getPersona(), s = getScenario();
    if (!p || !s) return;

    $('personaPillList').innerHTML = state.personas.map(x =>
      `<button type="button" data-pick-persona="${x.id}" class="btn ${x.id === p.id ? 'btn-primary' : ''}">${escapeHtml(x.name)}</button>`
    ).join('');
    $('pName').value = p.name;
    $('pRole').value = p.role;
    $('pHiddenGoal').value = p.hidden_goal;
    $('pStyle').value = p.style;
    $('pPatience').value = p.patience; $('pPatienceVal').textContent = `${p.patience}%`;
    $('pTech').value = p.tech; $('pTechVal').textContent = `${p.tech}%`;
    $('pClarity').value = p.clarity; $('pClarityVal').textContent = `${p.clarity}%`;
    $('pIndecision').value = p.indecision; $('pIndecisionVal').textContent = `${p.indecision}%`;
    $('pErrorRate').value = p.error_rate; $('pErrorRateVal').textContent = `${p.error_rate}%`;

    $('scenarioPillList').innerHTML = state.scenarios.map(x =>
      `<button type="button" data-pick-scenario="${x.id}" class="btn ${x.id === s.id ? 'btn-primary' : ''}">${escapeHtml(x.title)}</button>`
    ).join('');
    $('sTitle').value = s.title;
    $('sDomain').value = s.domain;
    $('sDesc').value = s.description;
    $('sOpening').value = s.opening;
    $('sSopRules').value = (s.sop_rules || []).join('\n');
  }

  function switchTab(tab) {
    state.activeTab = tab;
    ['arena', 'cognitive', 'workflow', 'dataset', 'builder'].forEach(t => {
      $(`tab-${t}`).classList.toggle('hidden', t !== tab);
    });
    document.querySelectorAll('.tab-btn').forEach(b => b.classList.toggle('active', b.dataset.tab === tab));
    if (tab === 'arena') { drawRadarChart(); drawEmotionChart(); }
    if (tab === 'cognitive') renderCognitiveInspector();
    if (tab === 'workflow') renderWorkflowTelemetry();
    if (tab === 'dataset') renderDatasetStudio();
    if (tab === 'builder') renderBuilder();
  }

  function renderAll() {
    renderSelectors();
    updateBadges();
    renderArena();
    if (state.activeTab === 'cognitive') renderCognitiveInspector();
    if (state.activeTab === 'workflow') renderWorkflowTelemetry();
    if (state.activeTab === 'dataset') renderDatasetStudio();
    if (state.activeTab === 'builder') renderBuilder();
  }

  // ==================== LLM SETTINGS MODAL ====================
  function openLlmModal() {
    $('setProvider').value = state.settings.llm_provider || 'offline';
    $('setBaseUrl').value = state.settings.llm_base_url || 'http://127.0.0.1:11434';
    $('setModel').value = state.settings.llm_model || 'qwen2.5:7b';
    $('setApiKey').value = state.settings.llm_api_key || '';
    $('setTemp').value = state.settings.temperature ?? 0.6;
    $('setTempVal').textContent = $('setTemp').value;
    $('llmTestBanner').classList.add('hidden');
    $('llmModal').classList.remove('hidden');
  }

  async function scanLocalLlm() {
    $('llmScanResult').textContent = 'กำลังสแกนหา Ollama (11434) และ LM Studio (1234)...';
    const res = await api('/api/llm/scan');
    const lines = [];
    if (res.ollama.reachable) {
      const mBtns = res.ollama.models.map(m => `<button type="button" class="btn pick-model-btn" data-prov="ollama" data-url="${res.ollama.base_url}" data-model="${escapeHtml(m)}">${escapeHtml(m)}</button>`).join(' ');
      lines.push(`<div><strong style="color:var(--success);">✓ พบ Ollama ในเครื่อง!</strong> ${mBtns || '(ยังไม่ได้ pull โมเดล — รัน <code>ollama pull qwen2.5:7b</code>)'}</div>`);
    } else {
      lines.push(`<div>• Ollama (127.0.0.1:11434): ยังไม่ได้เปิดใช้งาน</div>`);
    }
    if (res.lmstudio.reachable) {
      const mBtns = res.lmstudio.models.map(m => `<button type="button" class="btn pick-model-btn" data-prov="lmstudio" data-url="${res.lmstudio.base_url}/v1" data-model="${escapeHtml(m)}">${escapeHtml(m)}</button>`).join(' ');
      lines.push(`<div><strong style="color:var(--success);">✓ พบ LM Studio ในเครื่อง!</strong> ${mBtns || '(เปิด Local Server แล้วแต่ยังไม่โหลดโมเดล)'}</div>`);
    } else {
      lines.push(`<div>• LM Studio (127.0.0.1:1234): ยังไม่ได้เปิดใช้งาน</div>`);
    }
    $('llmScanResult').innerHTML = lines.join('');
  }

  // ==================== EVENTS ====================
  function bindEvents() {
    $('btnThemeToggle').addEventListener('click', toggleTheme);
    document.querySelectorAll('.tab-btn').forEach(b => b.addEventListener('click', () => switchTab(b.dataset.tab)));

    $('globalPersonaSelect').addEventListener('change', (e) => {
      state.selectedPersonaId = e.target.value;
      resetArena(true);
      resetWorkflowSim();
      showToast(`เปลี่ยนผู้ใช้งานจำลองเป็น ${getPersona().name}`);
    });
    $('globalScenarioSelect').addEventListener('change', (e) => {
      state.selectedScenarioId = e.target.value;
      resetArena(true);
      resetWorkflowSim();
      showToast(`เปลี่ยนสถานการณ์เป็น “${getScenario().title}”`);
    });

    document.querySelectorAll('.ai-mode-btn').forEach(b => b.addEventListener('click', () => {
      state.aiMode = b.dataset.aimode;
      recalculateArenaAggregates();
      renderArena();
    }));
    $('btnAutoRun').addEventListener('click', autoRunArena);
    $('btnStepTurn').addEventListener('click', () => executeSimulationStep());
    $('btnResetArena').addEventListener('click', () => resetArena(false));
    $('btnSaveEpisodeDataset').addEventListener('click', saveEpisodeToDataset);
    document.querySelectorAll('.inject-btn').forEach(b => b.addEventListener('click', () => executeSimulationStep(b.dataset.inject)));

    $('customHumanForm').addEventListener('submit', (e) => {
      e.preventDefault();
      const txt = $('customHumanInput').value.trim();
      if (!txt) return;
      $('customHumanInput').value = '';
      executeSimulationStep(null, txt);
    });

    $('arenaTranscript').addEventListener('click', (e) => {
      const card = e.target.closest('[data-inspect-turn]');
      if (!card) return;
      state.selectedCogTurnIdx = Number(card.dataset.inspectTurn);
      renderArena();
      showToast(`เลือกรอบที่ ${state.selectedCogTurnIdx + 1} — ดูวงจรความคิดได้ในแท็บ 2`);
    });

    // Cognitive Tuner
    const readCog = () => ({
      cog_empathy: $('cogEmpathy').checked,
      cog_memory: $('cogMemory').checked,
      cog_clarify: $('cogClarify').checked,
      cog_sop_flex: $('cogSopFlex').checked,
      cog_verbosity: Number($('cogVerbosity').value)
    });
    $('btnRecalcCognitive').addEventListener('click', async () => {
      state.settings = await api('/api/settings', { method: 'PUT', body: JSON.stringify(readCog()) });
      renderCognitiveInspector();
      showToast('บันทึกพารามิเตอร์ความคิดลง SQLite แล้ว');
    });
    $('btnPresetRobotic').addEventListener('click', async () => {
      state.settings = await api('/api/settings', {
        method: 'PUT',
        body: JSON.stringify({ cog_empathy: false, cog_memory: false, cog_clarify: false, cog_sop_flex: false, cog_verbosity: 35 })
      });
      renderCognitiveInspector();
      showToast('สลับเป็นโหมดแข็งทื่อแล้ว');
    });
    $('cogVerbosity').addEventListener('input', () => {
      const v = Number($('cogVerbosity').value);
      $('cogVerbosityLabel').textContent = v < 45 ? `กระชับ (${v}%)` : v > 75 ? `ละเอียด (${v}%)` : `สมดุล (${v}%)`;
    });
    $('cogTurnList').addEventListener('click', (e) => {
      const b = e.target.closest('[data-cog-turn]');
      if (!b) return;
      state.selectedCogTurnIdx = Number(b.dataset.cogTurn);
      renderCognitiveInspector();
    });

    // Workflow
    $('btnStartWfSim').addEventListener('click', runWorkflowSimulation);
    $('btnResetWfSim').addEventListener('click', resetWorkflowSim);
    $('btnLogWfDataset').addEventListener('click', saveWorkflowToDataset);

    // Dataset
    document.querySelectorAll('.ds-format-btn').forEach(b => b.addEventListener('click', () => {
      state.dsFormat = b.dataset.dsformat;
      renderDatasetStudio();
    }));
    $('dsMinScore').addEventListener('input', (e) => {
      state.dsMinScore = Number(e.target.value);
      renderDatasetStudio();
    });
    $('btnGenerateBatch').addEventListener('click', generateBatchDataset);
    $('dsSampleList').addEventListener('click', (e) => {
      const item = e.target.closest('[data-ds-id]');
      if (!item) return;
      state.selectedDsId = item.dataset.dsId;
      renderDatasetStudio();
    });
    $('btnCopyJsonl').addEventListener('click', async () => {
      const txt = await api(`/api/datasets/export?fmt=${state.dsFormat}&min_score=${state.dsMinScore}`);
      if (!txt) return showToast('ไม่มีรายการที่อนุมัติ');
      await navigator.clipboard.writeText(txt);
      showToast('คัดลอก JSONL ลงคลิปบอร์ดแล้ว');
    });

    // Builder
    ['pPatience', 'pTech', 'pClarity', 'pIndecision', 'pErrorRate'].forEach(id => {
      $(id).addEventListener('input', (e) => { $(`${id}Val`).textContent = `${e.target.value}%`; });
    });
    $('personaPillList').addEventListener('click', (e) => {
      const b = e.target.closest('[data-pick-persona]');
      if (!b) return;
      state.selectedPersonaId = b.dataset.pickPersona;
      renderBuilder();
      renderSelectors();
    });
    $('btnNewPersona').addEventListener('click', async () => {
      const created = await api('/api/personas', {
        method: 'POST',
        body: JSON.stringify({
          name: `ผู้ใช้ใหม่ #${state.personas.length + 1}`,
          role: 'พนักงาน/ลูกค้ากำหนดเอง',
          hidden_goal: 'ต้องการทางออกที่รวดเร็วและเข้าใจง่าย',
          style: 'สื่อสารตรงไปตรงมา',
          patience: 50, tech: 50, clarity: 50, indecision: 50, error_rate: 40
        })
      });
      state.personas.push(created);
      state.selectedPersonaId = created.id;
      renderAll();
      showToast('สร้าง Persona ใหม่ลง SQLite แล้ว');
    });
    $('personaForm').addEventListener('submit', async (e) => {
      e.preventDefault();
      const cur = getPersona();
      const updated = await api('/api/personas', {
        method: 'POST',
        body: JSON.stringify({
          id: cur.id,
          name: $('pName').value.trim(),
          role: $('pRole').value.trim(),
          hidden_goal: $('pHiddenGoal').value.trim(),
          style: $('pStyle').value.trim(),
          patience: Number($('pPatience').value),
          tech: Number($('pTech').value),
          clarity: Number($('pClarity').value),
          indecision: Number($('pIndecision').value),
          error_rate: Number($('pErrorRate').value)
        })
      });
      const idx = state.personas.findIndex(x => x.id === updated.id);
      if (idx >= 0) state.personas[idx] = updated;
      resetArena(true);
      resetWorkflowSim();
      switchTab('arena');
      showToast(`บันทึก Persona “${updated.name}” แล้ว`);
    });

    $('scenarioPillList').addEventListener('click', (e) => {
      const b = e.target.closest('[data-pick-scenario]');
      if (!b) return;
      state.selectedScenarioId = b.dataset.pickScenario;
      renderBuilder();
      renderSelectors();
    });
    $('btnNewScenario').addEventListener('click', async () => {
      const created = await api('/api/scenarios', {
        method: 'POST',
        body: JSON.stringify({
          title: `สถานการณ์องค์กร #${state.scenarios.length + 1}`,
          domain: 'Custom Enterprise',
          category_key: 'urgent_refund',
          description: 'สถานการณ์จำลองที่สร้างขึ้นใหม่สำหรับทดสอบ AI ขององค์กร',
          opening: 'สวัสดีครับ มีเรื่องด่วนต้องประสานงานตามเงื่อนไขของบริษัท ช่วยตรวจสอบให้หน่อยได้ไหม',
          sop_rules: ['รับฟังปัญหาและยืนยันความเข้าใจบริบทก่อน', 'ตรวจสอบเงื่อนไขตามนโยบายองค์กร', 'เสนอทางเลือกที่ชัดเจนพร้อมกรอบเวลาดำเนินการ']
        })
      });
      state.scenarios.push(created);
      state.selectedScenarioId = created.id;
      renderAll();
      showToast('สร้างสถานการณ์ใหม่ลง SQLite แล้ว');
    });
    $('scenarioForm').addEventListener('submit', async (e) => {
      e.preventDefault();
      const cur = getScenario();
      const rules = $('sSopRules').value.split('\n').map(r => r.trim()).filter(Boolean);
      const updated = await api('/api/scenarios', {
        method: 'POST',
        body: JSON.stringify({
          id: cur.id,
          title: $('sTitle').value.trim(),
          domain: $('sDomain').value.trim(),
          category_key: cur.category_key,
          description: $('sDesc').value.trim(),
          opening: $('sOpening').value.trim(),
          sop_rules: rules.length ? rules : cur.sop_rules,
          form_sample: cur.form_sample
        })
      });
      const idx = state.scenarios.findIndex(x => x.id === updated.id);
      if (idx >= 0) state.scenarios[idx] = updated;
      resetArena(true);
      resetWorkflowSim();
      switchTab('arena');
      showToast(`บันทึกสถานการณ์ “${updated.title}” แล้ว`);
    });

    // LLM Modal
    $('btnOpenLlmModal').addEventListener('click', openLlmModal);
    $('btnCloseLlmModal').addEventListener('click', () => $('llmModal').classList.add('hidden'));
    $('btnScanLocalLlm').addEventListener('click', scanLocalLlm);
    $('setTemp').addEventListener('input', (e) => { $('setTempVal').textContent = e.target.value; });
    $('setProvider').addEventListener('change', (e) => {
      const v = e.target.value;
      if (v === 'ollama') $('setBaseUrl').value = 'http://127.0.0.1:11434';
      if (v === 'lmstudio') $('setBaseUrl').value = 'http://127.0.0.1:1234/v1';
      if (v === 'openai_compatible' && $('setBaseUrl').value === 'http://127.0.0.1:11434') {
        $('setBaseUrl').value = 'http://127.0.0.1:8000/v1';
      }
    });
    $('openaiPresetBar').addEventListener('click', (e) => {
      const b = e.target.closest('.preset-oai-btn');
      if (!b) return;
      $('setProvider').value = 'openai_compatible';
      $('setBaseUrl').value = b.dataset.url;
      $('setModel').value = b.dataset.model;
      showToast(`ตั้งค่า Preset ${b.textContent} แล้ว — กรอก API Key (ถ้ามี) แล้วกดทดสอบได้เลย`);
    });
    $('llmScanResult').addEventListener('click', (e) => {
      const b = e.target.closest('.pick-model-btn');
      if (!b) return;
      $('setProvider').value = b.dataset.prov;
      $('setBaseUrl').value = b.dataset.url;
      $('setModel').value = b.dataset.model;
      showToast(`เลือกโมเดล ${b.dataset.model} แล้ว กดบันทึกเพื่อใช้งาน`);
    });
    $('llmTestBanner').addEventListener('click', (e) => {
      const b = e.target.closest('.pick-found-model');
      if (!b) return;
      $('setModel').value = b.dataset.model;
      showToast(`เลือกโมเดล ${b.dataset.model} แล้ว กดบันทึกการตั้งค่าได้เลย`);
    });
    $('btnTestLlm').addEventListener('click', async () => {
      const banner = $('llmTestBanner');
      banner.classList.remove('hidden');
      banner.style.color = 'var(--muted)';
      banner.textContent = 'กำลังทดสอบการเชื่อมต่อและดึงรายชื่อโมเดล...';
      const res = await api('/api/llm/test', {
        method: 'POST',
        body: JSON.stringify({
          llm_provider: $('setProvider').value,
          llm_base_url: $('setBaseUrl').value.trim(),
          llm_model: $('setModel').value.trim(),
          llm_api_key: $('setApiKey').value.trim()
        })
      });
      banner.style.color = res.ok ? 'var(--success)' : 'var(--error)';
      const modelChips = Array.isArray(res.models) && res.models.length
        ? `<div class="row" style="margin-top:6px;">${res.models.slice(0, 12).map(m =>
            `<button type="button" class="btn pick-found-model" data-model="${escapeHtml(m)}">${escapeHtml(m)}</button>`
          ).join('')}</div>`
        : '';
      banner.innerHTML = `<div>${res.ok ? '✓ ' : '✕ '}${escapeHtml(res.message)}</div>${modelChips}`;
    });
    $('llmSettingsForm').addEventListener('submit', async (e) => {
      e.preventDefault();
      state.settings = await api('/api/settings', {
        method: 'PUT',
        body: JSON.stringify({
          llm_provider: $('setProvider').value,
          llm_base_url: $('setBaseUrl').value.trim(),
          llm_model: $('setModel').value.trim(),
          llm_api_key: $('setApiKey').value.trim(),
          temperature: Number($('setTemp').value)
        })
      });
      updateLlmStatusBadge();
      $('llmModal').classList.add('hidden');
      showToast('บันทึกการตั้งค่า LLM เรียบร้อย');
    });
  }

  // ==================== START ====================
  initTheme();
  bindEvents();
  loadBootstrap().then(() => {
    resetArena(true);
    executeSimulationStep();
  }).catch(err => showToast(`เชื่อมต่อ Backend ไม่สำเร็จ: ${err.message}`));
})();
