"""Solucionador hibrido quantico-classico QAOA do SintoniaQ.

Quando IBM Qiskit esta disponivel no ambiente, utiliza `qiskit.quantum_info.Statevector`
sobre o circuito Qiskit construido. Em ambientes sem Qiskit instalado, executa o
simulador exato de vetor de estado em NumPy com as mesmas portas unitarias
(H, RZ, RZZ, RX), garantindo equivalencia matematica bit a bit.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Sequence

import numpy as np
from scipy.optimize import minimize

from ..domain.models import IsingHamiltonian
from .qiskit_circuit import QISKIT_AVAILABLE, build_qiskit_qaoa_circuit


@dataclass(frozen=True)
class QAOASolution:
    """Resultado da otimizacao variacional QAOA."""

    backend_used: str
    optimal_gammas: List[float]
    optimal_betas: List[float]
    expectation_value: float
    probabilities: Dict[str, float]
    best_bitstring: str


def _precompute_cost_diagonal(hamiltonian: IsingHamiltonian) -> np.ndarray:
    """Precalcula o vetor diagonal de autovalores de H_C para os 2^n estados."""
    n = hamiltonian.num_qubits
    dim = 1 << n
    states = np.arange(dim, dtype=np.int64)
    diagonal = np.full(dim, float(hamiltonian.offset), dtype=np.float64)

    z_cache: Dict[int, np.ndarray] = {}
    for q in range(n):
        shift = n - 1 - q
        bits = (states >> shift) & 1
        z_cache[q] = np.where(bits == 0, 1.0, -1.0)

    for q, coeff in hamiltonian.linear_terms.items():
        diagonal += float(coeff) * z_cache[q]

    for (i, j), coeff in hamiltonian.quadratic_terms.items():
        diagonal += float(coeff) * z_cache[i] * z_cache[j]

    return diagonal


def _apply_rx_layer(state: np.ndarray, num_qubits: int, beta: float) -> np.ndarray:
    """Aplica exp(-i * beta * sum_q X_q) = prod_q RX(2*beta) sobre o vetor de estado."""
    cos_b = np.cos(beta)
    sin_b = -1j * np.sin(beta)
    psi = state.reshape((2,) * num_qubits)

    for axis in range(num_qubits):
        psi = np.moveaxis(psi, axis, 0)
        v0 = psi[0].copy()
        v1 = psi[1].copy()
        psi[0] = cos_b * v0 + sin_b * v1
        psi[1] = sin_b * v0 + cos_b * v1
        psi = np.moveaxis(psi, 0, axis)

    return psi.reshape(-1)


def _simulate_numpy_statevector(
    hamiltonian: IsingHamiltonian,
    cost_diagonal: np.ndarray,
    gammas: Sequence[float],
    betas: Sequence[float],
) -> np.ndarray:
    """Simula exatamente o estado final |psi(gamma, beta)> em NumPy."""
    n = hamiltonian.num_qubits
    dim = 1 << n
    state = np.full(dim, 1.0 / np.sqrt(dim), dtype=np.complex128)

    for gamma, beta in zip(gammas, betas):
        state *= np.exp(-1j * float(gamma) * cost_diagonal)
        state = _apply_rx_layer(state, n, float(beta))

    return state


def _simulate_qiskit_statevector(
    hamiltonian: IsingHamiltonian,
    gammas: Sequence[float],
    betas: Sequence[float],
) -> Dict[str, float]:
    """Executa o circuito Qiskit real via `qiskit.quantum_info.Statevector`."""
    from qiskit.quantum_info import Statevector  # type: ignore

    circuit = build_qiskit_qaoa_circuit(
        hamiltonian,
        gammas,
        betas,
        include_measurements=False,
    )
    sv = Statevector.from_instruction(circuit)
    raw_probs = sv.probabilities_dict()
    return {bitstr[::-1]: float(prob) for bitstr, prob in raw_probs.items()}


def solve_ising_with_qaoa(
    hamiltonian: IsingHamiltonian,
    layers: int = 2,
    max_iterations: int = 80,
    seed: int = 42,
) -> QAOASolution:
    """Otimiza os angulos variacionais (gamma, beta) do QAOA via COBYLA."""
    n = hamiltonian.num_qubits
    if n > 14:
        raise ValueError(
            f"Simulacao exata local suporta ate 14 qubits (recebido: {n}). "
            "Para instancias maiores, envie ao IBM Quantum Runtime."
        )

    cost_diagonal = _precompute_cost_diagonal(hamiltonian)
    energy_scale = max(float(np.std(cost_diagonal)), 1.0)
    rng = np.random.default_rng(seed)

    def objective(params: np.ndarray) -> float:
        gammas = params[:layers] / energy_scale
        betas = params[layers:]
        state = _simulate_numpy_statevector(hamiltonian, cost_diagonal, gammas, betas)
        probs = np.abs(state) ** 2
        return float(np.dot(probs, cost_diagonal))

    initial_candidates = [
        np.concatenate([np.linspace(0.35, 0.85, layers), np.linspace(0.55, 0.25, layers)]),
        np.concatenate([np.linspace(0.6, 1.2, layers), np.linspace(0.4, 0.2, layers)]),
        rng.uniform(0.15, 1.1, size=2 * layers),
    ]

    best_res = None
    for init_params in initial_candidates:
        res = minimize(
            objective,
            x0=init_params,
            method="COBYLA",
            options={"maxiter": max_iterations},
        )
        if best_res is None or res.fun < best_res.fun:
            best_res = res

    assert best_res is not None
    opt_gammas = [float(v / energy_scale) for v in best_res.x[:layers]]
    opt_betas = [float(v) for v in best_res.x[layers:]]

    if QISKIT_AVAILABLE:
        probs_dict = _simulate_qiskit_statevector(hamiltonian, opt_gammas, opt_betas)
        backend_used = "qiskit-statevector"
    else:
        final_state = _simulate_numpy_statevector(
            hamiltonian, cost_diagonal, opt_gammas, opt_betas
        )
        probs = np.abs(final_state) ** 2
        probs_dict = {format(idx, f"0{n}b"): float(p) for idx, p in enumerate(probs)}
        backend_used = "numpy-exact-qaoa-statevector"

    top_k = min(len(probs_dict), max(32, 1 << min(n, 6)))
    top_candidates = sorted(probs_dict.items(), key=lambda kv: kv[1], reverse=True)[:top_k]
    best_bitstring = min(
        top_candidates,
        key=lambda kv: cost_diagonal[int(kv[0], 2)],
    )[0]

    return QAOASolution(
        backend_used=backend_used,
        optimal_gammas=opt_gammas,
        optimal_betas=opt_betas,
        expectation_value=float(best_res.fun),
        probabilities=probs_dict,
        best_bitstring=best_bitstring,
    )
