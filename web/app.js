"use strict";

const SCENARIOS = {
  tecnologia: {
    members: [
      { id: "M1", name: "Ana (Engenharia)", channel: "async_text", capacity: 6.0, focus: 0.95, ambiguity: 0.85 },
      { id: "M2", name: "Bruno (Produto)", channel: "sync_brief", capacity: 6.5, focus: 0.35, ambiguity: 0.25 },
      { id: "M3", name: "Carla (QA)", channel: "visual_checklist", capacity: 6.0, focus: 0.80, ambiguity: 0.70 }
    ],
    tasks: [
      { id: "T1", title: "Alinhamento rapido com stakeholders sobre escopo aberto", channel: "sync_brief", load: 2.5, deepFocus: false, objectivity: 0.35 },
      { id: "T2", title: "Validar checklist de acessibilidade WCAG AAA", channel: "visual_checklist", load: 3.0, deepFocus: true, objectivity: 0.95 },
      { id: "T3", title: "Refatorar modulo de autenticacao com spec literal", channel: "async_text", load: 3.5, deepFocus: true, objectivity: 0.92 }
    ]
  },
  financeiro: {
    members: [
      { id: "F1", name: "Diego (Controladoria)", channel: "visual_checklist", capacity: 6.0, focus: 0.90, ambiguity: 0.80 },
      { id: "F2", name: "Elisa (Atendimento)", channel: "sync_brief", capacity: 6.0, focus: 0.30, ambiguity: 0.20 },
      { id: "F3", name: "Fabio (Dados)", channel: "async_text", capacity: 6.5, focus: 0.85, ambiguity: 0.75 }
    ],
    tasks: [
      { id: "TF1", title: "Renegociar prazo aberto com fornecedor de logistica", channel: "sync_brief", load: 2.5, deepFocus: false, objectivity: 0.40 },
      { id: "TF2", title: "Documentar divergencias fiscais via resumo escrito", channel: "async_text", load: 3.5, deepFocus: true, objectivity: 0.88 },
      { id: "TF3", title: "Conferir planilha de reembolsos por criterios numerados", channel: "visual_checklist", load: 3.0, deepFocus: true, objectivity: 0.90 }
    ]
  },
  operacoes: {
    members: [
      { id: "O1", name: "Gabriela (Planejamento)", channel: "visual_checklist", capacity: 6.0, focus: 0.88, ambiguity: 0.78 },
      { id: "O2", name: "Henrique (Operacoes)", channel: "sync_brief", capacity: 6.5, focus: 0.28, ambiguity: 0.22 },
      { id: "O3", name: "Iara (Qualidade)", channel: "async_text", capacity: 6.0, focus: 0.92, ambiguity: 0.84 }
    ],
    tasks: [
      { id: "TO1", title: "Reorganizar escala de entregas com imprevistos em tempo real", channel: "sync_brief", load: 2.8, deepFocus: false, objectivity: 0.38 },
      { id: "TO2", title: "Atualizar manual tecnico de procedimentos escritos", channel: "async_text", load: 3.2, deepFocus: true, objectivity: 0.93 },
      { id: "TO3", title: "Auditar inventario do setor B via lista numerada", channel: "visual_checklist", load: 3.0, deepFocus: true, objectivity: 0.91 }
    ]
  }
};

let currentScenario = "tecnologia";
let lastExportReport = null;

function computeFriction(task, member) {
  const channelCost = task.channel === member.channel ? 0.0 : 2.5;
  const ambiguityCost = 3.0 * Math.max(0, 1 - task.objectivity) * member.ambiguity;
  const focusCost = task.deepFocus ? 2.0 * (1 - member.focus) : 0.7 * member.focus;
  const loadCost = 1.5 * (task.load / Math.max(member.capacity, 1.0));
  return +(channelCost + ambiguityCost + focusCost + loadCost).toFixed(4);
}

function buildQuboAndIsing(tasks, members) {
  const nTasks = tasks.length;
  const nMembers = members.length;
  const n = nTasks * nMembers;
  const Q = Array.from({ length: n }, () => new Float64Array(n));
  const pCov = 12.0;
  const pOv = 4.5;

  for (let t = 0; t < nTasks; t++) {
    for (let m = 0; m < nMembers; m++) {
      const idx = t * nMembers + m;
      Q[idx][idx] += computeFriction(tasks[t], members[m]) - pCov;
      for (let m2 = m + 1; m2 < nMembers; m2++) {
        Q[idx][t * nMembers + m2] += 2.0 * pCov;
      }
    }
  }

  for (let m = 0; m < nMembers; m++) {
    const cap = Math.max(members[m].capacity, 1.0);
    for (let t1 = 0; t1 < nTasks; t1++) {
      for (let t2 = t1 + 1; t2 < nTasks; t2++) {
        const combined = tasks[t1].load + tasks[t2].load;
        const excess = Math.max(0, combined - cap);
        const frag = tasks[t1].deepFocus !== tasks[t2].deepFocus ? 0.5 : 0.0;
        const pen = pOv * ((combined / cap) * 0.45 + excess + frag);
        const i = t1 * nMembers + m;
        const j = t2 * nMembers + m;
        Q[Math.min(i, j)][Math.max(i, j)] += pen;
      }
    }
  }

  const linear = {};
  const quadratic = [];
  let offset = 0;

  for (let i = 0; i < n; i++) {
    const qii = Q[i][i];
    if (Math.abs(qii) > 1e-9) {
      offset += 0.5 * qii;
      linear[i] = (linear[i] || 0) - 0.5 * qii;
    }
    for (let j = i + 1; j < n; j++) {
      const qij = Q[i][j] + Q[j][i];
      if (Math.abs(qij) > 1e-9) {
        offset += 0.25 * qij;
        linear[i] = (linear[i] || 0) - 0.25 * qij;
        linear[j] = (linear[j] || 0) - 0.25 * qij;
        quadratic.push([i, j, 0.25 * qij]);
      }
    }
  }

  return { n, Q, linear, quadratic, offset };
}

function simulateQaoaBrowser(ising, layers, noiseRate) {
  const n = ising.n;
  const dim = 1 << n;
  const diag = new Float64Array(dim);

  let minE = Infinity;
  let maxE = -Infinity;
  for (let s = 0; s < dim; s++) {
    let e = ising.offset;
    for (const [qStr, coeff] of Object.entries(ising.linear)) {
      const q = Number(qStr);
      const z = ((s >> (n - 1 - q)) & 1) === 0 ? 1 : -1;
      e += coeff * z;
    }
    for (const [i, j, coeff] of ising.quadratic) {
      const zi = ((s >> (n - 1 - i)) & 1) === 0 ? 1 : -1;
      const zj = ((s >> (n - 1 - j)) & 1) === 0 ? 1 : -1;
      e += coeff * zi * zj;
    }
    diag[s] = e;
    if (e < minE) minE = e;
    if (e > maxE) maxE = e;
  }

  let mean = 0;
  for (let s = 0; s < dim; s++) mean += diag[s];
  mean /= dim;
  let variance = 0;
  for (let s = 0; s < dim; s++) variance += (diag[s] - mean) ** 2;
  const scale = Math.max(Math.sqrt(variance / dim), 1.0);

  function runState(gammas, betas) {
    const re = new Float64Array(dim);
    const im = new Float64Array(dim);
    re.fill(1 / Math.sqrt(dim));

    for (let l = 0; l < layers; l++) {
      const g = gammas[l];
      for (let s = 0; s < dim; s++) {
        const theta = -g * diag[s];
        const c = Math.cos(theta);
        const sn = Math.sin(theta);
        const r = re[s];
        const m = im[s];
        re[s] = r * c - m * sn;
        im[s] = r * sn + m * c;
      }

      const b = betas[l];
      const cb = Math.cos(b);
      const sb = Math.sin(b);
      for (let q = 0; q < n; q++) {
        const bit = 1 << (n - 1 - q);
        for (let s = 0; s < dim; s++) {
          if ((s & bit) === 0) {
            const s1 = s | bit;
            const r0 = re[s], i0 = im[s];
            const r1 = re[s1], i1 = im[s1];
            re[s] = cb * r0 + sb * i1;
            im[s] = cb * i0 - sb * r1;
            re[s1] = cb * r1 + sb * i0;
            im[s1] = cb * i1 - sb * r0;
          }
        }
      }
    }

    const probs = new Float64Array(dim);
    let expVal = 0;
    for (let s = 0; s < dim; s++) {
      const p = re[s] * re[s] + im[s] * im[s];
      probs[s] = p;
      expVal += p * diag[s];
    }
    return { probs, expVal };
  }

  const gammas = Array.from({ length: layers }, (_, i) => (0.35 + 0.25 * i) / scale);
  const betas = Array.from({ length: layers }, (_, i) => 0.55 - 0.12 * i);
  let best = runState(gammas, betas);
  const history = [mean, best.expVal];

  const steps = [0.22, 0.1, 0.04];
  for (const step of steps) {
    for (let l = 0; l < layers; l++) {
      for (const delta of [-step / scale, step / scale]) {
        gammas[l] += delta;
        const cand = runState(gammas, betas);
        if (cand.expVal < best.expVal) {
          best = cand;
          history.push(best.expVal);
        } else {
          gammas[l] -= delta;
        }
      }
      for (const delta of [-step, step]) {
        betas[l] += delta;
        const cand = runState(gammas, betas);
        if (cand.expVal < best.expVal) {
          best = cand;
          history.push(best.expVal);
        } else {
          betas[l] -= delta;
        }
      }
    }
  }

  const eps = Math.min(Math.max(noiseRate, 0), 0.35);
  const noisyProbs = new Float64Array(dim);
  let noisyExp = 0;
  for (let s = 0; s < dim; s++) {
    noisyProbs[s] = (1 - eps) * best.probs[s] + eps * (1 / dim);
    noisyExp += noisyProbs[s] * diag[s];
  }

  const approxRatio = Math.max(0, Math.min(1, (maxE - noisyExp) / Math.max(maxE - minE, 1e-9)));

  const ranked = [];
  for (let s = 0; s < dim; s++) {
    ranked.push({
      bitstring: s.toString(2).padStart(n, "0"),
      prob: noisyProbs[s],
      energy: diag[s]
    });
  }
  ranked.sort((a, b) => b.prob - a.prob);
  const top64 = ranked.slice(0, 64);
  const winner = top64.reduce((acc, cur) => (cur.energy < acc.energy ? cur : acc), top64[0]);

  return {
    gammas,
    betas,
    winner,
    approxRatio,
    history,
    topProbs: ranked.slice(0, 5)
  };
}

function buildOpenQasm(ising, gammas, betas) {
  const lines = [
    "OPENQASM 3.0;",
    'include "stdgates.inc";',
    `// SintoniaQ QAOA | ${ising.n} qubits | ${gammas.length} camadas`,
    `qubit[${ising.n}] q;`,
    `bit[${ising.n}] c;`,
    ""
  ];
  for (let q = 0; q < ising.n; q++) lines.push(`h q[${q}];`);
  for (let l = 0; l < gammas.length; l++) {
    lines.push("", `// Camada ${l + 1} (gamma=${gammas[l].toFixed(4)}, beta=${betas[l].toFixed(4)})`);
    for (const [qStr, coeff] of Object.entries(ising.linear)) {
      lines.push(`rz(${(2 * gammas[l] * coeff).toFixed(5)}) q[${qStr}];`);
    }
    for (const [i, j, coeff] of ising.quadratic.slice(0, 12)) {
      lines.push(`cx q[${i}], q[${j}];`);
      lines.push(`rz(${(2 * gammas[l] * coeff).toFixed(5)}) q[${j}];`);
      lines.push(`cx q[${i}], q[${j}];`);
    }
    lines.push("barrier q;");
    for (let q = 0; q < ising.n; q++) {
      lines.push(`rx(${(2 * betas[l]).toFixed(5)}) q[${q}];`);
    }
  }
  lines.push("", "c = measure q;");
  return lines.join("\n");
}

function renderCircuitSvg(numQubits, layers) {
  const rowH = 24;
  const h = numQubits * rowH + 24;
  const w = 130 + layers * 165 + 75;
  let svg = `<svg viewBox="0 0 ${w} ${h}" width="${w}" height="${h}" role="img" aria-label="Circuito QAOA de ${numQubits} qubits">`;

  for (let q = 0; q < numQubits; q++) {
    const y = 18 + q * rowH;
    svg += `<text x="8" y="${y + 4}" font-size="11" fill="currentColor" font-family="monospace">q[${q}]</text>`;
    svg += `<line x1="48" y1="${y}" x2="${w - 20}" y2="${y}" stroke="currentColor" stroke-opacity="0.35" stroke-width="1.5"/>`;
    svg += `<rect x="58" y="${y - 9}" width="24" height="18" rx="4" fill="#0f766e"/>`;
    svg += `<text x="70" y="${y + 4}" text-anchor="middle" font-size="11" fill="#ffffff" font-weight="700">H</text>`;
  }

  for (let l = 0; l < layers; l++) {
    const xBase = 102 + l * 165;
    svg += `<rect x="${xBase}" y="8" width="74" height="${h - 16}" rx="8" fill="#3730a3" fill-opacity="0.14" stroke="#3730a3" stroke-width="1.4"/>`;
    svg += `<text x="${xBase + 37}" y="${h / 2 + 4}" text-anchor="middle" font-size="12" fill="currentColor" font-weight="700">U_C(γ${l + 1})</text>`;

    for (let q = 0; q < numQubits; q++) {
      const y = 18 + q * rowH;
      svg += `<rect x="${xBase + 88}" y="${y - 9}" width="54" height="18" rx="4" fill="#0f766e" fill-opacity="0.88"/>`;
      svg += `<text x="${xBase + 115}" y="${y + 4}" text-anchor="middle" font-size="10" fill="#ffffff" font-weight="600">RX(2β${l + 1})</text>`;
    }
  }

  const xM = w - 54;
  for (let q = 0; q < numQubits; q++) {
    const y = 18 + q * rowH;
    svg += `<rect x="${xM}" y="${y - 9}" width="28" height="18" rx="4" fill="#182220"/>`;
    svg += `<text x="${xM + 14}" y="${y + 4}" text-anchor="middle" font-size="10" fill="#ffffff" font-weight="700">M</text>`;
  }

  svg += "</svg>";
  return svg;
}

function renderConvergenceSvg(history) {
  const w = 310;
  const h = 155;
  const pad = 24;
  const minV = Math.min(...history);
  const maxV = Math.max(...history);
  const span = Math.max(maxV - minV, 1e-6);

  const pts = history.map((val, idx) => {
    const x = pad + (idx / Math.max(history.length - 1, 1)) * (w - 2 * pad);
    const y = h - pad - ((val - minV) / span) * (h - 2 * pad);
    return `${x.toFixed(1)},${y.toFixed(1)}`;
  }).join(" ");

  return `
    <svg viewBox="0 0 ${w} ${h}" width="100%" height="${h}" role="img" aria-label="Curva de convergencia de energia do QAOA">
      <line x1="${pad}" y1="${h - pad}" x2="${w - pad}" y2="${h - pad}" stroke="currentColor" stroke-opacity="0.35" />
      <line x1="${pad}" y1="${pad}" x2="${pad}" y2="${h - pad}" stroke="currentColor" stroke-opacity="0.35" />
      <polyline fill="none" stroke="#0f766e" stroke-width="2.5" points="${pts}" />
      <text x="${pad + 4}" y="${pad + 8}" font-size="10" fill="currentColor">Inicio: ${history[0].toFixed(1)}</text>
      <text x="${w - pad - 76}" y="${h - pad - 6}" font-size="10" fill="currentColor">Final: ${history[history.length - 1].toFixed(1)}</text>
    </svg>
  `;
}

function renderScenarioPreview() {
  const sc = SCENARIOS[currentScenario];
  const el = document.getElementById("scenario-preview");
  const channelLabels = {
    async_text: "Texto assincrono",
    sync_brief: "Alinhamento sincrono curto",
    visual_checklist: "Checklist visual"
  };

  el.innerHTML = `
    <h3>Integrantes (${sc.members.length})</h3>
    <ul>${sc.members.map((m) => `<li><strong>${m.name}</strong>: ${channelLabels[m.channel]} (capacidade ${m.capacity})</li>`).join("")}</ul>
    <h3>Demandas (${sc.tasks.length})</h3>
    <ul>${sc.tasks.map((t) => `<li><strong>${t.id}</strong>: ${t.title} (carga ${t.load})</li>`).join("")}</ul>
  `;
}

function runOptimization() {
  const sc = SCENARIOS[currentScenario];
  const layers = Number(document.getElementById("layers-select").value);
  const noisePct = Number(document.getElementById("noise-slider").value);
  document.getElementById("noise-value").textContent = `${noisePct}%`;

  const ising = buildQuboAndIsing(sc.tasks, sc.members);
  const result = simulateQaoaBrowser(ising, layers, noisePct / 100);

  const bitstr = result.winner.bitstring;
  const nMembers = sc.members.length;
  let quantumFriction = 0;
  let baselineFriction = 0;
  const memberLoads = Object.fromEntries(sc.members.map((m) => [m.name, { used: 0, cap: m.capacity }]));
  const assignments = [];
  const rowsHtml = [];

  sc.tasks.forEach((task, tIdx) => {
    baselineFriction += computeFriction(task, sc.members[tIdx % nMembers]);
    let assigned = null;
    for (let mIdx = 0; mIdx < nMembers; mIdx++) {
      if (bitstr[tIdx * nMembers + mIdx] === "1") {
        assigned = sc.members[mIdx];
      }
    }
    const chosen = assigned || sc.members[tIdx % nMembers];
    const fr = computeFriction(task, chosen);
    quantumFriction += fr;
    memberLoads[chosen.name].used += task.load;
    assignments.push({ task: task.id, title: task.title, member: chosen.name, load: task.load, friction: fr });

    rowsHtml.push(`
      <div class="assignment-item">
        <div>
          <strong>${task.id}: ${task.title}</strong>
          <div class="assignment-meta">Alocada para ${chosen.name}</div>
        </div>
        <div class="assignment-meta">Carga: ${task.load} | Friccao: ${fr.toFixed(2).replace(".", ",")}</div>
      </div>
    `);
  });

  const reduction = baselineFriction > 0
    ? (((baselineFriction - quantumFriction) / baselineFriction) * 100).toFixed(1)
    : "0.0";
  const approxPct = (result.approxRatio * 100).toFixed(1);

  document.getElementById("kpi-reduction").textContent = `${reduction.replace(".", ",")}%`;
  document.getElementById("kpi-approx").textContent = `${approxPct.replace(".", ",")}%`;
  document.getElementById("kpi-energy").textContent = result.winner.energy.toFixed(2).replace(".", ",");
  document.getElementById("kpi-qubits").textContent = `${ising.n} / p=${layers}`;
  document.getElementById("assignments-list").innerHTML = rowsHtml.join("");

  document.getElementById("load-bars").innerHTML = Object.entries(memberLoads).map(([name, info]) => {
    const pct = Math.min(100, (info.used / info.cap) * 100);
    return `
      <div class="prob-row">
        <span>${name.split(" ")[0]}</span>
        <div class="prob-bar-bg"><div class="prob-bar-fill" style="width:${pct.toFixed(0)}%"></div></div>
        <span>${info.used.toFixed(1).replace(".", ",")}/${info.cap.toFixed(1).replace(".", ",")}</span>
      </div>
    `;
  }).join("");

  document.getElementById("circuit-svg-wrap").innerHTML = renderCircuitSvg(ising.n, layers);
  document.getElementById("convergence-svg-wrap").innerHTML = renderConvergenceSvg(result.history);

  document.getElementById("probs-list").innerHTML = result.topProbs.map((item) => {
    const pct = (item.prob * 100).toFixed(1);
    return `
      <div class="prob-row">
        <code>|${item.bitstring}&gt;</code>
        <div class="prob-bar-bg"><div class="prob-bar-fill" style="width:${Math.min(100, item.prob * 100 * 4)}%"></div></div>
        <span>${pct.replace(".", ",")}%</span>
      </div>
    `;
  }).join("");

  const qasm = buildOpenQasm(ising, result.gammas, result.betas);
  document.getElementById("qasm-output").textContent = qasm;

  lastExportReport = {
    scenario: currentScenario,
    num_qubits: ising.n,
    qaoa_layers: layers,
    nisq_noise_pct: noisePct,
    best_bitstring: bitstr,
    friction_reduction_pct: Number(reduction),
    approximation_ratio_pct: Number(approxPct),
    assignments,
    openqasm3: qasm
  };
}

function bindUi() {
  document.querySelectorAll("[data-set-theme]").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.documentElement.dataset.theme = btn.dataset.setTheme;
      document.querySelectorAll("[data-set-theme]").forEach((b) => b.classList.remove("is-active"));
      btn.classList.add("is-active");
    });
  });

  document.querySelectorAll("[data-set-font]").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.documentElement.dataset.font = btn.dataset.setFont;
      document.querySelectorAll("[data-set-font]").forEach((b) => b.classList.remove("is-active"));
      btn.classList.add("is-active");
    });
  });

  const motionBtn = document.getElementById("toggle-motion");
  motionBtn.addEventListener("click", () => {
    const reduced = document.documentElement.dataset.motion === "reduced";
    document.documentElement.dataset.motion = reduced ? "normal" : "reduced";
    motionBtn.setAttribute("aria-pressed", String(!reduced));
    motionBtn.classList.toggle("is-active", !reduced);
  });

  document.querySelectorAll("[data-scenario]").forEach((btn) => {
    btn.addEventListener("click", () => {
      currentScenario = btn.dataset.scenario;
      document.querySelectorAll("[data-scenario]").forEach((b) => b.classList.remove("is-selected"));
      btn.classList.add("is-selected");
      renderScenarioPreview();
      runOptimization();
    });
  });

  document.getElementById("run-btn").addEventListener("click", runOptimization);
  document.getElementById("layers-select").addEventListener("change", runOptimization);
  document.getElementById("noise-slider").addEventListener("input", runOptimization);

  document.getElementById("copy-qasm-btn").addEventListener("click", async () => {
    const text = document.getElementById("qasm-output").textContent;
    try {
      await navigator.clipboard.writeText(text);
      document.getElementById("copy-qasm-btn").textContent = "Copiado!";
      setTimeout(() => {
        document.getElementById("copy-qasm-btn").textContent = "Copiar OpenQASM 3.0";
      }, 1800);
    } catch {
      document.getElementById("copy-qasm-btn").textContent = "Selecione e copie o bloco";
    }
  });

  document.getElementById("download-json-btn").addEventListener("click", () => {
    if (!lastExportReport) return;
    const blob = new Blob([JSON.stringify(lastExportReport, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `sintoniaq_${currentScenario}_qaoa.json`;
    a.click();
    URL.revokeObjectURL(url);
  });
}

bindUi();
renderScenarioPreview();
runOptimization();
