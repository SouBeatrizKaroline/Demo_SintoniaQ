"""Modelos de dominio imutaveis do SintoniaQ.

Privacidade por design (LGPD): nenhum dado clinico, diagnostico ou sensivel
e armazenado. Apenas preferencias operacionais de rotina e comunicacao.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Tuple


@dataclass(frozen=True)
class TeamMemberProfile:
    """Perfil estritamente operacional de um integrante da equipe."""

    member_id: str
    display_name: str
    role: str
    preferred_channel: str  # "async_text" | "sync_brief" | "visual_checklist"
    cognitive_capacity: float  # Orcamento cognitivo diario (1.0 a 10.0)
    deep_focus_affinity: float  # Afinidade com blocos de foco profundo (0.0 a 1.0)
    ambiguity_sensitivity: float  # Impacto de demandas sem criterio literal (0.0 a 1.0)


@dataclass(frozen=True)
class WorkTask:
    """Demanda operacional a ser alocada na equipe."""

    task_id: str
    title: str
    sector: str
    channel_required: str  # "async_text" | "sync_brief" | "visual_checklist"
    cognitive_load: float  # Carga cognitiva estimada (1.0 a 5.0)
    requires_deep_focus: bool
    objectivity_score: float  # Clareza operacional da demanda (0.0 a 1.0)


@dataclass(frozen=True)
class OptimizationConfig:
    """Hiperparametros do formulador QUBO e do circuito QAOA."""

    qaoa_layers: int = 2
    coverage_penalty: float = 12.0
    overload_penalty: float = 4.5
    ambiguity_weight: float = 3.0
    channel_mismatch_weight: float = 2.5
    focus_alignment_weight: float = 2.0
    max_optimizer_iterations: int = 60
    random_seed: int = 42


@dataclass(frozen=True)
class IsingHamiltonian:
    """Hamiltoniano de Ising equivalente a matriz QUBO.

    H(z) = sum_i h_i * Z_i + sum_{i<j} J_{ij} * Z_i * Z_j + offset
    """

    num_qubits: int
    linear_terms: Dict[int, float]
    quadratic_terms: Dict[Tuple[int, int], float]
    offset: float
    variable_labels: List[str] = field(default_factory=list)


@dataclass(frozen=True)
class AllocationAssignment:
    """Atribuicao individual de uma tarefa para um integrante."""

    task_id: str
    task_title: str
    member_id: str
    member_name: str
    friction_score: float
    cognitive_load: float


@dataclass(frozen=True)
class OptimizationReport:
    """Relatorio completo da execucao quantica e comparativo operacional."""

    backend_used: str
    num_qubits: int
    qaoa_layers: int
    best_bitstring: str
    best_qubo_energy: float
    ising_expectation_value: float
    optimal_gammas: List[float]
    optimal_betas: List[float]
    top_probabilities: List[Tuple[str, float]]
    assignments: List[AllocationAssignment]
    member_loads: Dict[str, float]
    valid_coverage: bool
    quantum_friction_total: float
    baseline_friction_total: float
    friction_reduction_pct: float
    openqasm3: str
