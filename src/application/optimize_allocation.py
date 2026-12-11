"""Caso de uso principal: otimizacao de alocacao cognitiva com QAOA."""

from __future__ import annotations

from dataclasses import asdict
from typing import Dict, List, Tuple

from ..domain.models import (
    OptimizationConfig,
    OptimizationReport,
    TeamMemberProfile,
    WorkTask,
)
from ..domain.qubo_formulator import (
    build_qubo_matrix,
    compute_naive_baseline_friction,
    decode_allocation,
    evaluate_qubo_energy,
    qubo_to_ising,
)
from ..quantum.benchmarks import evaluate_qaoa_benchmark
from ..quantum.qaoa_solver import solve_ising_with_qaoa
from ..quantum.qiskit_circuit import export_qaoa_openqasm3


def run_cognitive_allocation(
    tasks: List[WorkTask],
    members: List[TeamMemberProfile],
    config: OptimizationConfig | None = None,
) -> OptimizationReport:
    """Executa o fluxo completo QUBO -> Ising -> QAOA -> Relatorio operacional."""
    cfg = config or OptimizationConfig()
    q_matrix, labels = build_qubo_matrix(tasks, members, cfg)
    hamiltonian = qubo_to_ising(q_matrix, labels)

    solution = solve_ising_with_qaoa(
        hamiltonian=hamiltonian,
        layers=cfg.qaoa_layers,
        max_iterations=cfg.max_optimizer_iterations,
        seed=cfg.random_seed,
    )

    assignments, member_loads, valid_coverage, quantum_friction = decode_allocation(
        bitstring=solution.best_bitstring,
        tasks=tasks,
        members=members,
        config=cfg,
    )
    baseline_friction = compute_naive_baseline_friction(tasks, members, cfg)

    if baseline_friction > 1e-9:
        reduction = round(
            ((baseline_friction - quantum_friction) / baseline_friction) * 100.0,
            2,
        )
    else:
        reduction = 0.0

    top_probs = sorted(
        solution.probabilities.items(),
        key=lambda kv: kv[1],
        reverse=True,
    )[:5]

    openqasm3 = export_qaoa_openqasm3(
        hamiltonian=hamiltonian,
        gammas=solution.optimal_gammas,
        betas=solution.optimal_betas,
    )

    return OptimizationReport(
        backend_used=solution.backend_used,
        num_qubits=hamiltonian.num_qubits,
        qaoa_layers=cfg.qaoa_layers,
        best_bitstring=solution.best_bitstring,
        best_qubo_energy=round(
            evaluate_qubo_energy(solution.best_bitstring, q_matrix), 4
        ),
        ising_expectation_value=round(solution.expectation_value, 4),
        optimal_gammas=[round(g, 4) for g in solution.optimal_gammas],
        optimal_betas=[round(b, 4) for b in solution.optimal_betas],
        top_probabilities=[(b, round(p, 4)) for b, p in top_probs],
        assignments=assignments,
        member_loads=member_loads,
        valid_coverage=valid_coverage,
        quantum_friction_total=quantum_friction,
        baseline_friction_total=baseline_friction,
        friction_reduction_pct=reduction,
        openqasm3=openqasm3,
    )


def run_cognitive_allocation_with_benchmark(
    tasks: List[WorkTask],
    members: List[TeamMemberProfile],
    config: OptimizationConfig | None = None,
) -> dict:
    """Executa alocacao QAOA e anexa metricas exatas de benchmark quantico."""
    cfg = config or OptimizationConfig()
    q_matrix, labels = build_qubo_matrix(tasks, members, cfg)
    hamiltonian = qubo_to_ising(q_matrix, labels)
    solution = solve_ising_with_qaoa(
        hamiltonian=hamiltonian,
        layers=cfg.qaoa_layers,
        max_iterations=cfg.max_optimizer_iterations,
        seed=cfg.random_seed,
    )
    report = run_cognitive_allocation(tasks, members, cfg)
    benchmark = evaluate_qaoa_benchmark(hamiltonian, solution)
    payload = asdict(report)
    payload["benchmark"] = asdict(benchmark)
    return payload


def get_preset_scenarios() -> Dict[str, Tuple[List[WorkTask], List[TeamMemberProfile]]]:
    """Retorna cenarios reais multissetoriais (Tecnologia, Financeiro e Operacoes)."""
    tech_members = [
        TeamMemberProfile(
            member_id="M1",
            display_name="Ana (Engenharia)",
            role="Desenvolvimento Backend",
            preferred_channel="async_text",
            cognitive_capacity=6.0,
            deep_focus_affinity=0.95,
            ambiguity_sensitivity=0.85,
        ),
        TeamMemberProfile(
            member_id="M2",
            display_name="Bruno (Produto)",
            role="Analise Funcional",
            preferred_channel="sync_brief",
            cognitive_capacity=6.5,
            deep_focus_affinity=0.35,
            ambiguity_sensitivity=0.25,
        ),
        TeamMemberProfile(
            member_id="M3",
            display_name="Carla (QA)",
            role="Qualidade e Testes",
            preferred_channel="visual_checklist",
            cognitive_capacity=6.0,
            deep_focus_affinity=0.80,
            ambiguity_sensitivity=0.70,
        ),
    ]
    tech_tasks = [
        WorkTask(
            task_id="T1",
            title="Alinhamento rapido com stakeholders sobre escopo aberto",
            sector="Tecnologia",
            channel_required="sync_brief",
            cognitive_load=2.5,
            requires_deep_focus=False,
            objectivity_score=0.35,
        ),
        WorkTask(
            task_id="T2",
            title="Validar checklist de acessibilidade WCAG AAA",
            sector="Tecnologia",
            channel_required="visual_checklist",
            cognitive_load=3.0,
            requires_deep_focus=True,
            objectivity_score=0.95,
        ),
        WorkTask(
            task_id="T3",
            title="Refatorar modulo de autenticacao com spec literal",
            sector="Tecnologia",
            channel_required="async_text",
            cognitive_load=3.5,
            requires_deep_focus=True,
            objectivity_score=0.92,
        ),
    ]

    finance_members = [
        TeamMemberProfile(
            member_id="F1",
            display_name="Diego (Controladoria)",
            role="Auditoria de Lancamentos",
            preferred_channel="visual_checklist",
            cognitive_capacity=6.0,
            deep_focus_affinity=0.90,
            ambiguity_sensitivity=0.80,
        ),
        TeamMemberProfile(
            member_id="F2",
            display_name="Elisa (Atendimento)",
            role="Negociacao com Fornecedores",
            preferred_channel="sync_brief",
            cognitive_capacity=6.0,
            deep_focus_affinity=0.30,
            ambiguity_sensitivity=0.20,
        ),
        TeamMemberProfile(
            member_id="F3",
            display_name="Fabio (Dados)",
            role="Conciliacao Bancaria",
            preferred_channel="async_text",
            cognitive_capacity=6.5,
            deep_focus_affinity=0.85,
            ambiguity_sensitivity=0.75,
        ),
    ]
    finance_tasks = [
        WorkTask(
            task_id="TF1",
            title="Renegociar prazo aberto com fornecedor de logistica",
            sector="Financeiro",
            channel_required="sync_brief",
            cognitive_load=2.5,
            requires_deep_focus=False,
            objectivity_score=0.40,
        ),
        WorkTask(
            task_id="TF2",
            title="Documentar divergencias fiscais via resumo escrito",
            sector="Financeiro",
            channel_required="async_text",
            cognitive_load=3.5,
            requires_deep_focus=True,
            objectivity_score=0.88,
        ),
        WorkTask(
            task_id="TF3",
            title="Conferir planilha de reembolsos por criterios numerados",
            sector="Financeiro",
            channel_required="visual_checklist",
            cognitive_load=3.0,
            requires_deep_focus=True,
            objectivity_score=0.90,
        ),
    ]

    ops_members = [
        TeamMemberProfile(
            member_id="O1",
            display_name="Gabriela (Planejamento)",
            role="Roteirizacao e Estoque",
            preferred_channel="visual_checklist",
            cognitive_capacity=6.0,
            deep_focus_affinity=0.88,
            ambiguity_sensitivity=0.78,
        ),
        TeamMemberProfile(
            member_id="O2",
            display_name="Henrique (Operacoes)",
            role="Coordenacao de Turno",
            preferred_channel="sync_brief",
            cognitive_capacity=6.5,
            deep_focus_affinity=0.28,
            ambiguity_sensitivity=0.22,
        ),
        TeamMemberProfile(
            member_id="O3",
            display_name="Iara (Qualidade)",
            role="Documentacao de Processos",
            preferred_channel="async_text",
            cognitive_capacity=6.0,
            deep_focus_affinity=0.92,
            ambiguity_sensitivity=0.84,
        ),
    ]
    ops_tasks = [
        WorkTask(
            task_id="TO1",
            title="Reorganizar escala de entregas com imprevistos em tempo real",
            sector="Operacoes",
            channel_required="sync_brief",
            cognitive_load=2.8,
            requires_deep_focus=False,
            objectivity_score=0.38,
        ),
        WorkTask(
            task_id="TO2",
            title="Atualizar manual tecnico de procedimentos escritos",
            sector="Operacoes",
            channel_required="async_text",
            cognitive_load=3.2,
            requires_deep_focus=True,
            objectivity_score=0.93,
        ),
        WorkTask(
            task_id="TO3",
            title="Auditar inventario do setor B via lista numerada",
            sector="Operacoes",
            channel_required="visual_checklist",
            cognitive_load=3.0,
            requires_deep_focus=True,
            objectivity_score=0.91,
        ),
    ]

    return {
        "tecnologia": (tech_tasks, tech_members),
        "financeiro": (finance_tasks, finance_members),
        "operacoes": (ops_tasks, ops_members),
    }


def report_to_dict(report: OptimizationReport) -> dict:
    """Serializa o relatorio de otimizacao para JSON limpo."""
    return asdict(report)
