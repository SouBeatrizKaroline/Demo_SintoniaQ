"""Interface Streamlit do SintoniaQ com execucao real de QAOA em Qiskit 1.x."""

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

st.set_page_config(
    page_title="SintoniaQ | Alocacao Cognitiva com Qiskit QAOA",
    page_icon="Q",
    layout="wide",
)

st.title("SintoniaQ")
st.caption(
    "Otimizacao de alocacao de tarefas por afinidade cognitiva e comunicacao objetiva usando QUBO, Hamiltoniano de Ising e QAOA em IBM Qiskit 1.x."
)

if QISKIT_AVAILABLE:
    st.success(f"Motor IBM Qiskit ativo no servidor (versao {QISKIT_VERSION}).")
else:
    st.warning("Qiskit nao detectado no ambiente; executando fallback exato em NumPy.")

presets = get_preset_scenarios()
sector_labels = {
    "tecnologia": "Tecnologia (Engenharia e Produto)",
    "financeiro": "Financeiro (Auditoria e Compliance)",
    "operacoes": "Operacoes (Logistica e Qualidade)",
}

with st.sidebar:
    st.header("Parametros do Circuito QAOA")
    sector_key = st.selectbox(
        "Setor operacional",
        options=list(presets.keys()),
        format_func=lambda k: sector_labels.get(k, k),
    )
    qaoa_layers = st.slider("Camadas QAOA (p)", min_value=1, max_value=3, value=2)
    penalty_weight = st.slider(
        "Penalidade de cobertura unica", min_value=4.0, max_value=16.0, value=8.5, step=0.5
    )
    max_iterations = st.slider(
        "Iteracoes do otimizador classico (COBYLA)",
        min_value=20,
        max_value=120,
        value=60,
        step=10,
    )
    run_button = st.button("Executar otimizacao QAOA", type="primary", use_container_width=True)

tasks, members = presets[sector_key]

col_left, col_right = st.columns(2)
with col_left:
    st.subheader("Demandas do cenario")
    st.dataframe(
        [
            {
                "ID": t.task_id,
                "Demanda": t.title,
                "Canal": t.channel_required,
                "Carga": t.cognitive_load,
                "Foco profundo": "Sim" if t.requires_deep_focus else "Nao",
                "Objetividade": t.objectivity_score,
            }
            for t in tasks
        ],
        use_container_width=True,
        hide_index=True,
    )

with col_right:
    st.subheader("Perfis operacionais (sem dados clinicos)")
    st.dataframe(
        [
            {
                "ID": m.member_id,
                "Pessoa": m.display_name,
                "Funcao": m.role,
                "Canal preferido": m.preferred_channel,
                "Capacidade": m.cognitive_capacity,
                "Afinidade foco": m.deep_focus_affinity,
            }
            for m in members
        ],
        use_container_width=True,
        hide_index=True,
    )

if run_button or "last_report" not in st.session_state or st.session_state.get("last_sector") != sector_key:
    with st.spinner("Construindo matriz QUBO, Hamiltoniano de Ising e executando QAOA no Qiskit..."):
        cfg = OptimizationConfig(
            qaoa_layers=qaoa_layers,
            penalty_weight=penalty_weight,
            max_optimizer_iterations=max_iterations,
        )
        report = run_cognitive_allocation(tasks, members, cfg)
        st.session_state["last_report"] = report
        st.session_state["last_sector"] = sector_key

report = st.session_state["last_report"]
report_dict = report_to_dict(report)

st.subheader("Resultado da otimizacao quantica")
m1, m2, m3, m4 = st.columns(4)
m1.metric("Reducao de atrito cognitivo", f"{report.friction_reduction_pct:.2f}%")
m2.metric("Atrito quantico (QAOA)", f"{report.quantum_friction_total:.2f}")
m3.metric("Atrito sem otimizacao", f"{report.baseline_friction_total:.2f}")
m4.metric("Cobertura valida", "Sim" if report.valid_coverage else "Ajustar penalidade")

st.write(
    f"Backend executado: `{report.backend_used}` | Qubits: `{report.num_qubits}` | Bitstring selecionada: `{report.best_bitstring}`"
)

st.subheader("Alocacao recomendada")
st.dataframe(
    [
        {
            "ID": a.task_id,
            "Demanda": a.task_title,
            "Responsavel": a.member_name,
            "Atrito estimado": round(a.friction_score, 3),
            "Carga cognitiva": a.cognitive_load,
        }
        for a in report.assignments
    ],
    use_container_width=True,
    hide_index=True,
)

with st.expander("Circuito OpenQASM 3.0 gerado pelo Qiskit"):
    st.code(report.openqasm3, language="text")
    st.download_button(
        "Baixar circuito OpenQASM 3.0",
        data=report.openqasm3,
        file_name=f"sintoniaq_{sector_key}.qasm",
        mime="text/plain",
    )

with st.expander("Exportar relatorio completo em JSON"):
    json_payload = json.dumps(report_dict, ensure_ascii=False, indent=2)
    st.download_button(
        "Baixar relatorio JSON",
        data=json_payload,
        file_name=f"sintoniaq_relatorio_{sector_key}.json",
        mime="application/json",
    )
    st.json(report_dict)
