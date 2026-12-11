"""Testes unitarios para formulacao QUBO, equivalencia Ising, QAOA, benchmark e ruido NISQ."""

from __future__ import annotations

import unittest

from src.application.optimize_allocation import (
    get_preset_scenarios,
    run_cognitive_allocation,
    run_cognitive_allocation_with_benchmark,
)
from src.domain.models import OptimizationConfig, TeamMemberProfile, WorkTask
from src.domain.qubo_formulator import (
    build_qubo_matrix,
    evaluate_ising_energy,
    evaluate_qubo_energy,
    qubo_to_ising,
)
from src.quantum.benchmarks import (
    build_nisq_noisy_distribution,
    evaluate_qaoa_benchmark,
)
from src.quantum.qaoa_solver import solve_ising_with_qaoa
from src.quantum.qiskit_circuit import export_qaoa_openqasm3


class TestSintoniaQ(unittest.TestCase):
    def setUp(self) -> None:
        self.members = [
            TeamMemberProfile(
                member_id="M1",
                display_name="Integrante A",
                role="Engenharia",
                preferred_channel="async_text",
                cognitive_capacity=6.0,
                deep_focus_affinity=0.95,
                ambiguity_sensitivity=0.85,
            ),
            TeamMemberProfile(
                member_id="M2",
                display_name="Integrante B",
                role="Produto",
                preferred_channel="sync_brief",
                cognitive_capacity=6.0,
                deep_focus_affinity=0.30,
                ambiguity_sensitivity=0.20,
            ),
        ]
        self.tasks = [
            WorkTask(
                task_id="T1",
                title="Implementacao com especificacao literal",
                sector="Tecnologia",
                channel_required="async_text",
                cognitive_load=3.5,
                requires_deep_focus=True,
                objectivity_score=0.95,
            ),
            WorkTask(
                task_id="T2",
                title="Reuniao exploratoria de escopo",
                sector="Tecnologia",
                channel_required="sync_brief",
                cognitive_load=2.5,
                requires_deep_focus=False,
                objectivity_score=0.30,
            ),
        ]
        self.config = OptimizationConfig(qaoa_layers=2, max_optimizer_iterations=60)

    def test_qubo_to_ising_exact_equivalence_all_states(self) -> None:
        """Verifica equivalencia exata E_QUBO(x) == E_Ising(z) em todos os 2^n estados."""
        q_matrix, labels = build_qubo_matrix(self.tasks, self.members, self.config)
        hamiltonian = qubo_to_ising(q_matrix, labels)
        n = hamiltonian.num_qubits
        self.assertEqual(n, 4)

        for state_idx in range(1 << n):
            bitstring = format(state_idx, f"0{n}b")
            e_qubo = evaluate_qubo_energy(bitstring, q_matrix)
            e_ising = evaluate_ising_energy(bitstring, hamiltonian)
            self.assertAlmostEqual(e_qubo, e_ising, places=6)

    def test_qaoa_finds_optimal_low_friction_allocation(self) -> None:
        """Garante que o QAOA encontra alocacao valida e alinhada as preferencias."""
        report = run_cognitive_allocation(self.tasks, self.members, self.config)
        self.assertTrue(report.valid_coverage)
        self.assertEqual(len(report.assignments), 2)

        by_task = {a.task_id: a.member_id for a in report.assignments}
        self.assertEqual(by_task["T1"], "M1")
        self.assertEqual(by_task["T2"], "M2")

    def test_openqasm3_export_contains_standard_gates(self) -> None:
        """Valida sintaxe essencial OpenQASM 3.0 compativel com IBM Quantum."""
        q_matrix, labels = build_qubo_matrix(self.tasks, self.members, self.config)
        hamiltonian = qubo_to_ising(q_matrix, labels)
        qasm = export_qaoa_openqasm3(hamiltonian, [0.4, 0.7], [0.5, 0.3])

        self.assertIn("OPENQASM 3.0;", qasm)
        self.assertIn('include "stdgates.inc";', qasm)
        self.assertIn("qubit[4] q;", qasm)
        self.assertIn("h q[0];", qasm)
        self.assertIn("rx(", qasm)
        self.assertIn("c = measure q;", qasm)

    def test_all_three_preset_scenarios_run_cleanly(self) -> None:
        """Executa cenarios de Tecnologia, Financeiro e Operacoes (9 qubits cada)."""
        scenarios = get_preset_scenarios()
        self.assertEqual(set(scenarios.keys()), {"tecnologia", "financeiro", "operacoes"})

        for name, (tasks, members) in scenarios.items():
            report = run_cognitive_allocation(
                tasks,
                members,
                OptimizationConfig(qaoa_layers=2, max_optimizer_iterations=60),
            )
            self.assertEqual(report.num_qubits, 9, msg=name)
            self.assertTrue(report.valid_coverage, msg=name)
            self.assertGreater(report.friction_reduction_pct, 50.0, msg=name)

    def test_exact_benchmark_and_approximation_ratio(self) -> None:
        """Valida razao de aproximacao e correspondencia com otimo global exato."""
        q_matrix, labels = build_qubo_matrix(self.tasks, self.members, self.config)
        hamiltonian = qubo_to_ising(q_matrix, labels)
        solution = solve_ising_with_qaoa(hamiltonian, layers=2)
        bench = evaluate_qaoa_benchmark(hamiltonian, solution)

        self.assertTrue(bench.matched_exact_optimum)
        self.assertGreaterEqual(bench.approximation_ratio, 0.75)
        self.assertLessEqual(bench.approximation_ratio, 1.0)
        self.assertLess(bench.qaoa_expected_energy, bench.random_expected_energy)

    def test_nisq_noise_simulation_preserves_valid_distribution(self) -> None:
        """Confirma que a distribuicao com ruido NISQ soma aproximadamente 1.0."""
        ideal = {"1001": 0.72, "0110": 0.18, "1010": 0.10}
        noisy = build_nisq_noisy_distribution(
            ideal, depolarizing_rate=0.03, readout_error=0.015, shots=1024, seed=7
        )
        self.assertAlmostEqual(sum(noisy.values()), 1.0, places=2)
        self.assertEqual(max(noisy, key=noisy.get), "1001")

    def test_allocation_with_benchmark_payload(self) -> None:
        """Verifica serializacao completa do relatorio com bloco de benchmark."""
        payload = run_cognitive_allocation_with_benchmark(self.tasks, self.members, self.config)
        self.assertIn("benchmark", payload)
        self.assertTrue(payload["benchmark"]["matched_exact_optimum"])

    def test_privacy_by_design_no_clinical_fields(self) -> None:
        """Confirma que o modelo de perfil nao armazena atributos clinicos."""
        field_names = set(TeamMemberProfile.__dataclass_fields__.keys())
        forbidden = {"diagnosis", "diagnostico", "cid", "laudo", "medication", "medicacao"}
        self.assertTrue(field_names.isdisjoint(forbidden))


if __name__ == "__main__":
    unittest.main()
