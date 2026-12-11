"""Demonstracao executavel em linha de comando do motor SintoniaQ (QAOA/QUBO)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.application.optimize_allocation import (
    get_preset_scenarios,
    run_cognitive_allocation,
)
from src.domain.models import OptimizationConfig


def main() -> None:
    scenarios = get_preset_scenarios()
    tasks, members = scenarios["tecnologia"]
    report = run_cognitive_allocation(
        tasks=tasks,
        members=members,
        config=OptimizationConfig(qaoa_layers=2),
    )

    print("=== SintoniaQ: Otimizacao Quantica de Carga Cognitiva ===")
    print(f"Backend utilizado: {report.backend_used}")
    print(f"Qubits: {report.num_qubits} | Camadas QAOA: {report.qaoa_layers}")
    print(f"Melhor bitstring: {report.best_bitstring}")
    print(f"Energia QUBO: {report.best_qubo_energy} | Cobertura valida: {report.valid_coverage}")
    print(
        f"Friccao quantica: {report.quantum_friction_total} vs. "
        f"Base sequencial: {report.baseline_friction_total} "
        f"(reducao de {report.friction_reduction_pct}%)"
    )
    print("\nAtribuicoes recomendadas:")
    for item in report.assignments:
        print(
            f"  - {item.task_title} -> {item.member_name} "
            f"(carga: {item.cognitive_load}, friccao: {item.friction_score})"
        )
    print("\nTrecho OpenQASM 3.0 (pronto para IBM Quantum Composer):")
    print("\n".join(report.openqasm3.splitlines()[:14]))


if __name__ == "__main__":
    main()
