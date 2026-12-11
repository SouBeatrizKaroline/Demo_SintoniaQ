"""Construtor de circuitos QAOA com IBM Qiskit 1.x e exportacao OpenQASM 3.0.

Suporta:
- Construcao nativa de `qiskit.QuantumCircuit` e `qiskit.quantum_info.SparsePauliOp`.
- Exportacao deterministica de OpenQASM 3.0 compativel com IBM Quantum Composer
  e IBM Quantum Platform, mesmo em ambientes leves sem Qiskit instalado.
- Adaptador opcional para execucao em hardware real da IBM via `qiskit-ibm-runtime`.
"""

from __future__ import annotations

from typing import Any, List, Sequence, Tuple

from ..domain.models import IsingHamiltonian

try:
    from qiskit import QuantumCircuit  # type: ignore
    from qiskit.quantum_info import SparsePauliOp  # type: ignore

    QISKIT_AVAILABLE = True
except ImportError:
    QuantumCircuit = Any  # type: ignore
    SparsePauliOp = Any  # type: ignore
    QISKIT_AVAILABLE = False


def build_qiskit_sparse_pauli_op(hamiltonian: IsingHamiltonian) -> Any:
    """Constroi um `SparsePauliOp` do Qiskit a partir do Hamiltoniano de Ising."""
    if not QISKIT_AVAILABLE:
        raise RuntimeError(
            "IBM Qiskit nao esta instalado neste ambiente. "
            "Execute `pip install -r requirements.txt` para construir objetos Qiskit."
        )

    n = hamiltonian.num_qubits
    pauli_terms: List[Tuple[str, float]] = []

    if abs(hamiltonian.offset) > 1e-12:
        pauli_terms.append(("I" * n, float(hamiltonian.offset)))

    for idx, coeff in hamiltonian.linear_terms.items():
        chars = ["I"] * n
        chars[n - 1 - idx] = "Z"
        pauli_terms.append(("".join(chars), float(coeff)))

    for (i, j), coeff in hamiltonian.quadratic_terms.items():
        chars = ["I"] * n
        chars[n - 1 - i] = "Z"
        chars[n - 1 - j] = "Z"
        pauli_terms.append(("".join(chars), float(coeff)))

    if not pauli_terms:
        pauli_terms.append(("I" * n, 0.0))

    return SparsePauliOp.from_list(pauli_terms)


def build_qiskit_qaoa_circuit(
    hamiltonian: IsingHamiltonian,
    gammas: Sequence[float],
    betas: Sequence[float],
    include_measurements: bool = True,
) -> Any:
    """Constroi o circuito QAOA parametrizado em IBM Qiskit 1.x."""
    if not QISKIT_AVAILABLE:
        raise RuntimeError(
            "IBM Qiskit nao esta instalado neste ambiente. "
            "Use `export_qaoa_openqasm3` ou instale `qiskit>=1.2.0`."
        )

    n = hamiltonian.num_qubits
    circuit = QuantumCircuit(n, n if include_measurements else 0, name="SintoniaQ_QAOA")

    for q in range(n):
        circuit.h(q)

    for gamma, beta in zip(gammas, betas):
        for q, h_val in sorted(hamiltonian.linear_terms.items()):
            circuit.rz(2.0 * float(gamma) * float(h_val), q)

        for (i, j), j_val in sorted(hamiltonian.quadratic_terms.items()):
            circuit.rzz(2.0 * float(gamma) * float(j_val), i, j)

        circuit.barrier()

        for q in range(n):
            circuit.rx(2.0 * float(beta), q)

    if include_measurements:
        circuit.barrier()
        circuit.measure(range(n), range(n))

    return circuit


def export_qaoa_openqasm3(
    hamiltonian: IsingHamiltonian,
    gammas: Sequence[float],
    betas: Sequence[float],
) -> str:
    """Gera codigo OpenQASM 3.0 valido pronto para IBM Quantum Composer."""
    n = hamiltonian.num_qubits
    lines = [
        "OPENQASM 3.0;",
        'include "stdgates.inc";',
        f"// SintoniaQ QAOA | {n} qubits | {len(gammas)} camadas",
        f"qubit[{n}] q;",
        f"bit[{n}] c;",
        "",
        "// Superposicao uniforme inicial",
    ]
    for q in range(n):
        lines.append(f"h q[{q}];")

    for layer_idx, (gamma, beta) in enumerate(zip(gammas, betas), start=1):
        lines.append("")
        lines.append(f"// Camada QAOA {layer_idx} (gamma={gamma:.4f}, beta={beta:.4f})")
        for q, h_val in sorted(hamiltonian.linear_terms.items()):
            angle = 2.0 * float(gamma) * float(h_val)
            lines.append(f"rz({angle:.6f}) q[{q}];")

        for (i, j), j_val in sorted(hamiltonian.quadratic_terms.items()):
            angle = 2.0 * float(gamma) * float(j_val)
            lines.append(f"cx q[{i}], q[{j}];")
            lines.append(f"rz({angle:.6f}) q[{j}];")
            lines.append(f"cx q[{i}], q[{j}];")

        lines.append("barrier q;")
        for q in range(n):
            lines.append(f"rx({2.0 * float(beta):.6f}) q[{q}];")

    lines.append("")
    lines.append("// Medicao na base computacional")
    lines.append("c = measure q;")
    return "\n".join(lines)


def submit_to_ibm_quantum_runtime(
    hamiltonian: IsingHamiltonian,
    gammas: Sequence[float],
    betas: Sequence[float],
    backend_name: str = "ibm_brisbane",
    shots: int = 2048,
) -> dict:
    """Executa o circuito QAOA em hardware real IBM Quantum via Qiskit Runtime SamplerV2.

    Requer token configurado previamente (`QiskitRuntimeService.save_account`).
    """
    try:
        from qiskit.transpiler.preset_passmanagers import generate_preset_pass_manager  # type: ignore
        from qiskit_ibm_runtime import QiskitRuntimeService, SamplerV2  # type: ignore
    except ImportError as exc:
        raise RuntimeError(
            "Instale `qiskit` e `qiskit-ibm-runtime` para enviar jobs ao IBM Quantum."
        ) from exc

    circuit = build_qiskit_qaoa_circuit(hamiltonian, gammas, betas, include_measurements=True)
    service = QiskitRuntimeService()
    backend = service.backend(backend_name)
    pass_manager = generate_preset_pass_manager(backend=backend, optimization_level=2)
    isa_circuit = pass_manager.run(circuit)

    sampler = SamplerV2(mode=backend)
    job = sampler.run([isa_circuit], shots=shots)
    result = job.result()
    counts = result[0].data.c.get_counts()
    return {
        "backend": backend_name,
        "job_id": job.job_id(),
        "shots": shots,
        "counts": counts,
    }
