"""Interface acessivel do SintoniaQ com execucao real de QAOA em IBM Qiskit."""

from __future__ import annotations

import json
import streamlit as st

from src.application.optimize_allocation import (
    get_preset_scenarios,
    report_to_dict,
    run_cognitive_allocation,
)
from src.domain.models import OptimizationConfig
from src.quantum.qiskit_circuit import QISKIT_AVAILABLE

try:
    import qiskit  # type: ignore

    QISKIT_VERSION = getattr(qiskit, "__version__", "ativo")
except ImportError:
    QISKIT_VERSION = "indisponivel"

CHANNEL_LABELS = {
    "async_text": "Texto escrito (assincrono)",
    "sync_brief": "Alinhamento rapido (voz/video)",
    "visual_checklist": "Lista visual numerada",
}

SECTOR_LABELS = {
    "tecnologia": "Tecnologia (Engenharia e Produto)",
    "financeiro": "Financeiro (Auditoria e Compliance)",
    "operacoes": "Operacoes (Logistica e Qualidade)",
}

st.set_page_config(
    page_title="SintoniaQ | Distribuicao justa de tarefas com Qiskit",
    page_icon="Q",
    layout="wide",
)

with st.sidebar:
    st.markdown("### Conforto visual")
    visual_mode = st.radio(
        "Modo de leitura",
        options=["Modo Calmo", "Alto Contraste WCAG AAA"],
        horizontal=True,
    )
    large_font = st.toggle("Aumentar tamanho da letra (120%)", value=False)

high_contrast = visual_mode == "Alto Contraste WCAG AAA"
bg_page = "#FFFFFF" if high_contrast else "#F7FAF9"
bg_card = "#FFFFFF"
border_card = "#111827" if high_contrast else "#D5E6E2"
text_main = "#000000" if high_contrast else "#132A2E"
text_muted = "#1F2937" if high_contrast else "#425E63"
accent = "#0B5D56" if high_contrast else "#0F766E"
font_scale = "1.15rem" if large_font else "1.0rem"

st.markdown(
    f"""
    <style>
      .stApp {{
        background-color: {bg_page};
        color: {text_main};
        font-size: {font_scale};
      }}
      .sq-hero {{
        background: {bg_card};
        border: 1.5px solid {border_card};
        border-radius: 18px;
        padding: 1.35rem 1.5rem;
        margin-bottom: 1.1rem;
      }}
      .sq-badge {{
        display: inline-block;
        background: #E6F4F1;
        color: {accent};
        border: 1px solid #99D5C9;
        border-radius: 999px;
        padding: 0.25rem 0.75rem;
        font-size: 0.85rem;
        font-weight: 600;
        margin-bottom: 0.6rem;
      }}
      .sq-title {{
        margin: 0;
        font-size: 2rem;
        font-weight: 800;
        color: {text_main};
      }}
      .sq-sub {{
        margin: 0.4rem 0 0 0;
        color: {text_muted};
        font-size: 1.05rem;
        line-height: 1.5;
      }}
      .sq-card {{
        background: {bg_card};
        border: 1.5px solid {border_card};
        border-radius: 14px;
        padding: 0.95rem 1.1rem;
        height: 100%;
      }}
      .sq-card-label {{
        font-size: 0.85rem;
        color: {text_muted};
        margin-bottom: 0.25rem;
      }}
      .sq-card-value {{
        font-size: 1.45rem;
        font-weight: 700;
        color: {text_main};
      }}
      .sq-card-note {{
        font-size: 0.82rem;
        color: {accent};
        margin-top: 0.2rem;
        font-weight: 600;
      }}
      .sq-bar-wrap {{
        background: #E6F0EE;
        border-radius: 999px;
        height: 12px;
        width: 100%;
        overflow: hidden;
        margin-top: 0.35rem;
      }}
      .sq-bar-fill {{
        height: 100%;
        border-radius: 999px;
      }}
    </style>
    """,
    unsafe_allow_html=True,
)

engine_badge = (
    f"Otimizacao quantica ativa (IBM Qiskit {QISKIT_VERSION}) | Privacidade LGPD (zero dados clinicos)"
    if QISKIT_AVAILABLE
    else "Simulador quantico local | Privacidade LGPD (zero dados clinicos)"
)

st.markdown(
    f"""
    <div class="sq-hero">
      <div class="sq-badge">{engine_badge}</div>
      <h1 class="sq-title">SintoniaQ</h1>
      <p class="sq-sub">
        Organize as tarefas da equipe respeitando o jeito de trabalhar de cada pessoa. O SintoniaQ usa otimizacao quantica para combinar canal de comunicacao preferido, necessidade de foco profundo e limite diario de carga, reduzindo o desgaste sem pedir nenhum diagnostico medico.
      </p>
    </div>
    """,
    unsafe_allow_html=True,
)

presets = get_preset_scenarios()

with st.sidebar:
    st.markdown("---")
    st.markdown("### Escolha a equipe e as prioridades")
    sector_key = st.selectbox(
        "Area da empresa",
        options=list(presets.keys()),
        format_func=lambda k: SECTOR_LABELS.get(k, k),
    )

    st.caption("Defina o quanto cada cuidado pesa na distribuicao das tarefas:")
    w_channel = st.slider("Respeitar canal preferido (texto/lista/voz)", 1.0, 5.0, 2.5, 0.5)
    w_ambiguity = st.slider("Proteger contra tarefas pouco objetivas", 1.0, 5.0, 3.0, 0.5)
    w_focus = st.slider("Preservar blocos de foco profundo", 1.0, 5.0, 2.0, 0.5)
    w_overload = st.slider("Evitar sobrecarga diaria", 1.0, 8.0, 4.5, 0.5)

    with st.expander("Ajustes tecnicos (computacao quantica)"):
        qaoa_layers = st.slider("Camadas do circuito QAOA (p)", 1, 3, 2)
        coverage_penalty = st.slider("Penalidade de cobertura unica", 6.0, 20.0, 12.0, 1.0)
        max_iterations = st.slider("Iteracoes do otimizador (COBYLA)", 20, 120, 60, 10)

    run_button = st.button("Distribuir tarefas com Qiskit", type="primary", use_container_width=True)

tasks, members = presets[sector_key]

current_key = (
    sector_key,
    w_channel,
    w_ambiguity,
    w_focus,
    w_overload,
    qaoa_layers,
    coverage_penalty,
    max_iterations,
)

if run_button or st.session_state.get("sq_key") != current_key:
    with st.spinner("Calculando a combinacao com menor desgaste cognitivo no IBM Qiskit..."):
        cfg = OptimizationConfig(
            qaoa_layers=qaoa_layers,
            coverage_penalty=coverage_penalty,
            overload_penalty=w_overload,
            ambiguity_weight=w_ambiguity,
            channel_mismatch_weight=w_channel,
            focus_alignment_weight=w_focus,
            max_optimizer_iterations=max_iterations,
        )
        report = run_cognitive_allocation(tasks, members, cfg)
        st.session_state["sq_key"] = current_key
        st.session_state["sq_report"] = report

report = st.session_state["sq_report"]
report_dict = report_to_dict(report)

c1, c2, c3, c4 = st.columns(4)
with c1:
    st.markdown(
        f"""
        <div class="sq-card">
          <div class="sq-card-label">Reducao de desgaste cognitivo</div>
          <div class="sq-card-value">{report.friction_reduction_pct:.1f}%</div>
          <div class="sq-card-note">comparado a distribuicao sem critero</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
with c2:
    st.markdown(
        f"""
        <div class="sq-card">
          <div class="sq-card-label">Atrito com SintoniaQ</div>
          <div class="sq-card-value">{report.quantum_friction_total:.2f} pts</div>
          <div class="sq-card-note">contra {report.baseline_friction_total:.2f} pts sem otimizacao</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
with c3:
    status_txt = "100% cobertas" if report.valid_coverage else "Ajustar penalidade"
    st.markdown(
        f"""
        <div class="sq-card">
          <div class="sq-card-label">Tarefas atribuidas</div>
          <div class="sq-card-value">{status_txt}</div>
          <div class="sq-card-note">{len(tasks)} demandas para {len(members)} pessoas</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
with c4:
    st.markdown(
        f"""
        <div class="sq-card">
          <div class="sq-card-label">Motor quantico</div>
          <div class="sq-card-value">{report.num_qubits} qubits</div>
          <div class="sq-card-note">{report.backend_used}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

st.markdown("### Quem fica com cada tarefa (sugestao recomendada)")
task_map = {t.task_id: t for t in tasks}
member_map = {m.member_id: m for m in members}

alloc_rows = []
for a in report.assignments:
    t_obj = task_map.get(a.task_id)
    m_obj = member_map.get(a.member_id)
    req_ch = CHANNEL_LABELS.get(t_obj.channel_required, "-") if t_obj else "-"
    pref_ch = CHANNEL_LABELS.get(m_obj.preferred_channel, "-") if m_obj else "-"
    match_label = "Combinacao ideal" if (t_obj and m_obj and t_obj.channel_required == m_obj.preferred_channel) else "Adaptavel"
    alloc_rows.append(
        {
            "Demanda": a.task_title,
            "Pessoa recomendada": a.member_name,
            "Canal da tarefa": req_ch,
            "Preferencia da pessoa": pref_ch,
            "Sintonia": match_label,
            "Carga": f"{a.cognitive_load:.1f}",
        }
    )

st.dataframe(alloc_rows, use_container_width=True, hide_index=True)

st.markdown("### Equilibrio de carga diaria por pessoa")
load_cols = st.columns(len(members))
for col, m in zip(load_cols, members):
    used = float(report.member_loads.get(m.member_id, 0.0))
    pct = min(100.0, (used / max(m.cognitive_capacity, 0.1)) * 100.0)
    bar_color = "#0F766E" if pct <= 80 else ("#D97706" if pct <= 100 else "#B91C1C")
    with col:
        st.markdown(
            f"""
            <div class="sq-card">
              <div class="sq-card-label">{m.role}</div>
              <div class="sq-card-value" style="font-size:1.15rem;">{m.display_name}</div>
              <div class="sq-card-note">{used:.1f} de {m.cognitive_capacity:.1f} pts ({pct:.0f}%)</div>
              <div class="sq-bar-wrap">
                <div class="sq-bar-fill" style="width:{pct:.0f}%; background:{bar_color};"></div>
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

with st.expander("Ver detalhes das demandas e perfis da equipe"):
    c_left, c_right = st.columns(2)
    with c_left:
        st.markdown("**Demandas do cenario**")
        st.dataframe(
            [
                {
                    "Demanda": t.title,
                    "Canal": CHANNEL_LABELS.get(t.channel_required, t.channel_required),
                    "Carga": t.cognitive_load,
                    "Foco profundo": "Sim" if t.requires_deep_focus else "Nao",
                }
                for t in tasks
            ],
            use_container_width=True,
            hide_index=True,
        )
    with c_right:
        st.markdown("**Preferencias operacionais (sem dados clinicos)**")
        st.dataframe(
            [
                {
                    "Pessoa": m.display_name,
                    "Funcao": m.role,
                    "Canal preferido": CHANNEL_LABELS.get(m.preferred_channel, m.preferred_channel),
                    "Capacidade diaria": m.cognitive_capacity,
                }
                for m in members
            ],
            use_container_width=True,
            hide_index=True,
        )

with st.expander("Como a computacao quantica calculou essa distribuicao (IBM Qiskit e OpenQASM 3.0)"):
    st.write(
        "Cada combinacao entre tarefa e pessoa vira um qubit em uma matriz QUBO, convertida em Hamiltoniano de Ising e otimizada com QAOA no IBM Qiskit. O algoritmo busca o estado de menor energia, que corresponde ao menor atrito cognitivo respeitando a capacidade de cada integrante."
    )
    st.write(
        f"Backend: `{report.backend_used}` | Qiskit: `{QISKIT_VERSION}` | Qubits: `{report.num_qubits}` | Bitstring: `{report.best_bitstring}`"
    )
    st.code(report.openqasm3, language="text")
    b1, b2 = st.columns(2)
    with b1:
        st.download_button(
            "Baixar circuito OpenQASM 3.0",
            data=report.openqasm3,
            file_name=f"sintoniaq_{sector_key}.qasm",
            mime="text/plain",
            use_container_width=True,
        )
    with b2:
        json_payload = json.dumps(report_dict, ensure_ascii=False, indent=2)
        st.download_button(
            "Baixar relatorio completo (JSON)",
            data=json_payload,
            file_name=f"sintoniaq_relatorio_{sector_key}.json",
            mime="application/json",
            use_container_width=True,
        )
