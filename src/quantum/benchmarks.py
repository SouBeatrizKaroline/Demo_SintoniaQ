"""Benchmark exato e metricas de qualidade quantica (Razao de Aproximacao)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict

import numpy as np

from ..domain.models import IsingHamiltonian
from .qaoa_solver import QAOASolution, _precompute_cost_diagonal


@dataclass(frozen=True)
class QuantumBenchmarkMetrics:
    """Metricas comparativas entre QAOA, otimo global exato e amostragem aleatoria."""

    exact_min_energy: float
    exact_max_energy: float
    exact_best_bitstring: str
    random_expected_energy: float
    qaoa_expected_energy: float
    approximation_ratio: float
    ground_state_probability: float
    matched_exact_optimum: bool


def evaluate_qaoa_benchmark(
    hamiltonian: IsingHamiltonian,
    solution: QAOASolution,
) -> QuantumBenchmarkMetrics:
    """Compara o resultado QAOA contra o estado fundamental exato do Hamiltoniano."""
    cost_diag = _precompute_cost_diagonal(hamiltonian)
    min_idx = int(np.argmin(cost_diag))
    min_energy = float(cost_diag[min_idx])
    max_energy = float(np.max(cost_diag))
    exact_best_bitstring = format(min_idx, f"0{hamiltonian.num_qubits}b")

    random_expected = float(np.mean(cost_diag))
    qaoa_expected = float(solution.expectation_value)

    span = max(max_energy - min_energy, 1e-9)
    approx_ratio = float(np.clip((max_energy - qaoa_expected) / span, 0.0, 1.0))

    ground_prob = sum(
        prob
        for bitstr, prob in solution.probabilities.items()
        if abs(float(cost_diag[int(bitstr, 2)]) - min_energy) <= 1e-6
    )

    chosen_energy = float(cost_diag[int(solution.best_bitstring, 2)])
    matched_optimum = abs(chosen_energy - min_energy) <= 1e-6

    return QuantumBenchmarkMetrics(
        exact_min_energy=round(min_energy, 4),
        exact_max_energy=round(max_energy, 4),
        exact_best_bitstring=exact_best_bitstring,
        random_expected_energy=round(random_expected, 4),
        qaoa_expected_energy=round(qaoa_expected, 4),
        approximation_ratio=round(approx_ratio, 4),
        ground_state_probability=round(float(ground_prob), 4),
        matched_exact_optimum=matched_optimum,
    )


def build_nisq_noisy_distribution(
    ideal_probabilities: Dict[str, float],
    depolarizing_rate: float = 0.02,
    readout_error: float = 0.015,
    shots: int = 2048,
    seed: int = 42,
) -> Dict[str, float]:
    """Simula efeito de ruido depolarizante e erro de leitura tipicos de chips NISQ.

    Permite avaliar a robustez da alocacao sob ruido de hardware quantico real.
    """
    if not ideal_probabilities:
        return {}

    rng = np.random.default_rng(seed)
    bitstrings = list(ideal_probabilities.keys())
    probs = np.array([ideal_probabilities[b] for b in bitstrings], dtype=float)
    probs = probs / max(float(np.sum(probs)), 1e-12)

    n_states = len(bitstrings)
    dep = float(np.clip(depolarizing_rate, 0.0, 0.5))
    mixed_probs = (1.0 - dep) * probs + dep * (1.0 / n_states)
    mixed_probs /= float(np.sum(mixed_probs))

    sampled_indices = rng.choice(n_states, size=shots, p=mixed_probs)
    counts: Dict[str, int] = {}
    ro = float(np.clip(readout_error, 0.0, 0.25))

    for idx in sampled_indices:
        bits = list(bitstrings[int(idx)])
        if ro > 0.0:
            flips = rng.random(len(bits)) < ro
            for pos, flip in enumerate(flips):
                if flip:
                    bits[pos] = "1" if bits[pos] == "0" else "0"
        noisy_b = "".join(bits)
        counts[noisy_b] = counts.get(noisy_b, 0) + 1

    return {b: round(c / shots, 4) for b, c in counts.items()}


def build_qiskit_aer_noise_model(
    single_qubit_error: float = 0.002,
    two_qubit_error: float = 0.015,
    readout_error: float = 0.015,
):
    """Constroi um `NoiseModel` real do `qiskit-aer` quando instalado no ambiente."""
    try:
        from qiskit_aer.noise import (  # type: ignore
            NoiseModel,
            ReadoutError,
            depolarizing_error,
        )
    except ImportError as exc:
        raise RuntimeError(
            "Instale `qiskit-aer` para utilizar o NoiseModel nativo do IBM Qiskit."
        ) from exc

    noise_model = NoiseModel()
    err_1q = depolarizing_error(single_qubit_error, 1)
    err_2q = depolarizing_error(two_qubit_error, 2)
    ro_err = ReadoutError(
        [[1.0 - readout_error, readout_error], [readout_error, 1.0 - readout_error]]
    )

    noise_model.add_all_qubit_quantum_error(err_1q, ["h", "rz", "rx"])
    noise_model.add_all_qubit_quantum_error(err_2q, ["cx", "rzz"])
    noise_model.add_all_qubit_readout_error(ro_err)
    return noise_model
