"""Formulacao matematica QUBO e conversao analitica para Hamiltoniano de Ising.

Cada variavel binaria x_{t, m} in {0, 1} representa a decisao de atribuir
a tarefa t ao integrante m da equipe.
"""

from __future__ import annotations

from typing import Dict, List, Tuple

import numpy as np

from .models import (
    AllocationAssignment,
    IsingHamiltonian,
    OptimizationConfig,
    TeamMemberProfile,
    WorkTask,
)


def compute_pair_friction(
    task: WorkTask,
    member: TeamMemberProfile,
    config: OptimizationConfig,
) -> float:
    """Calcula o custo operacional de friccao cognitiva entre tarefa e integrante."""
    channel_cost = (
        0.0
        if task.channel_required == member.preferred_channel
        else config.channel_mismatch_weight
    )

    ambiguity_gap = max(0.0, 1.0 - task.objectivity_score)
    ambiguity_cost = config.ambiguity_weight * ambiguity_gap * member.ambiguity_sensitivity

    if task.requires_deep_focus:
        focus_cost = config.focus_alignment_weight * (1.0 - member.deep_focus_affinity)
    else:
        focus_cost = config.focus_alignment_weight * 0.35 * member.deep_focus_affinity

    capacity_ratio = task.cognitive_load / max(member.cognitive_capacity, 1.0)
    load_cost = 1.5 * capacity_ratio

    return round(channel_cost + ambiguity_cost + focus_cost + load_cost, 6)


def build_qubo_matrix(
    tasks: List[WorkTask],
    members: List[TeamMemberProfile],
    config: OptimizationConfig,
) -> Tuple[np.ndarray, List[str]]:
    """Constroi a matriz QUBO triangular superior Q para minimizacao de energia.

    Termos incluidos:
    1. Friccao operacional individual (diagonal).
    2. Cobertura exata de cada tarefa: P_cov * (sum_m x_{t,m} - 1)^2.
    3. Protecao contra sobrecarga cognitiva por integrante:
       penalidade quadratica quando duas tarefas somadas excedem a capacidade.
    """
    num_tasks = len(tasks)
    num_members = len(members)
    n_vars = num_tasks * num_members
    q_matrix = np.zeros((n_vars, n_vars), dtype=float)
    labels: List[str] = []

    def var_index(t_idx: int, m_idx: int) -> int:
        return t_idx * num_members + m_idx

    for t_idx, task in enumerate(tasks):
        for m_idx, member in enumerate(members):
            labels.append(f"{task.task_id}->{member.member_id}")
            idx = var_index(t_idx, m_idx)
            q_matrix[idx, idx] += compute_pair_friction(task, member, config)

    p_cov = config.coverage_penalty
    for t_idx in range(num_tasks):
        for m1 in range(num_members):
            i = var_index(t_idx, m1)
            q_matrix[i, i] -= p_cov
            for m2 in range(m1 + 1, num_members):
                j = var_index(t_idx, m2)
                q_matrix[i, j] += 2.0 * p_cov

    p_ov = config.overload_penalty
    for m_idx, member in enumerate(members):
        capacity = max(member.cognitive_capacity, 1.0)
        for t1 in range(num_tasks):
            for t2 in range(t1 + 1, num_tasks):
                combined_load = tasks[t1].cognitive_load + tasks[t2].cognitive_load
                excess = max(0.0, combined_load - capacity)
                fragmentation_bonus = (
                    0.5
                    if tasks[t1].requires_deep_focus != tasks[t2].requires_deep_focus
                    else 0.0
                )
                interaction_penalty = p_ov * (
                    (combined_load / capacity) * 0.45 + excess + fragmentation_bonus
                )
                i = var_index(t1, m_idx)
                j = var_index(t2, m_idx)
                if i < j:
                    q_matrix[i, j] += interaction_penalty
                else:
                    q_matrix[j, i] += interaction_penalty

    return q_matrix, labels


def evaluate_qubo_energy(bitstring: str, q_matrix: np.ndarray) -> float:
    """Calcula a energia QUBO E(x) = x^T Q x para um vetor binario."""
    x = np.array([int(bit) for bit in bitstring], dtype=float)
    return float(x @ q_matrix @ x)


def qubo_to_ising(
    q_matrix: np.ndarray,
    variable_labels: List[str],
) -> IsingHamiltonian:
    """Converte matriz QUBO para Hamiltoniano de Ising via substituicao x_i = (1 - Z_i) / 2."""
    n = q_matrix.shape[0]
    linear: Dict[int, float] = {}
    quadratic: Dict[Tuple[int, int], float] = {}
    offset = 0.0

    for i in range(n):
        q_ii = float(q_matrix[i, i])
        if abs(q_ii) > 1e-12:
            offset += 0.5 * q_ii
            linear[i] = linear.get(i, 0.0) - 0.5 * q_ii

        for j in range(i + 1, n):
            q_ij = float(q_matrix[i, j] + q_matrix[j, i])
            if abs(q_ij) > 1e-12:
                offset += 0.25 * q_ij
                linear[i] = linear.get(i, 0.0) - 0.25 * q_ij
                linear[j] = linear.get(j, 0.0) - 0.25 * q_ij
                quadratic[(i, j)] = quadratic.get((i, j), 0.0) + 0.25 * q_ij

    linear_clean = {k: v for k, v in linear.items() if abs(v) > 1e-12}
    quadratic_clean = {k: v for k, v in quadratic.items() if abs(v) > 1e-12}

    return IsingHamiltonian(
        num_qubits=n,
        linear_terms=linear_clean,
        quadratic_terms=quadratic_clean,
        offset=offset,
        variable_labels=list(variable_labels),
    )


def evaluate_ising_energy(bitstring: str, hamiltonian: IsingHamiltonian) -> float:
    """Avalia a energia do Hamiltoniano de Ising para um estado computacional."""
    z = [1.0 if bit == "0" else -1.0 for bit in bitstring]
    energy = hamiltonian.offset
    for idx, coeff in hamiltonian.linear_terms.items():
        energy += coeff * z[idx]
    for (i, j), coeff in hamiltonian.quadratic_terms.items():
        energy += coeff * z[i] * z[j]
    return float(energy)


def decode_allocation(
    bitstring: str,
    tasks: List[WorkTask],
    members: List[TeamMemberProfile],
    config: OptimizationConfig,
) -> Tuple[List[AllocationAssignment], Dict[str, float], bool, float]:
    """Decodifica a bitstring otima em atribuicoes legiveis e metricas de carga."""
    num_members = len(members)
    assignments: List[AllocationAssignment] = []
    member_loads: Dict[str, float] = {m.display_name: 0.0 for m in members}
    valid_coverage = True
    total_friction = 0.0

    for t_idx, task in enumerate(tasks):
        assigned_members = []
        for m_idx, member in enumerate(members):
            bit = bitstring[t_idx * num_members + m_idx]
            if bit == "1":
                assigned_members.append(member)

        if len(assigned_members) != 1:
            valid_coverage = False

        for member in assigned_members:
            friction = compute_pair_friction(task, member, config)
            total_friction += friction
            member_loads[member.display_name] = round(
                member_loads[member.display_name] + task.cognitive_load,
                2,
            )
            assignments.append(
                AllocationAssignment(
                    task_id=task.task_id,
                    task_title=task.title,
                    member_id=member.member_id,
                    member_name=member.display_name,
                    friction_score=round(friction, 3),
                    cognitive_load=task.cognitive_load,
                )
            )

    return assignments, member_loads, valid_coverage, round(total_friction, 3)


def compute_naive_baseline_friction(
    tasks: List[WorkTask],
    members: List[TeamMemberProfile],
    config: OptimizationConfig,
) -> float:
    """Simula uma distribuicao sequencial sem protecao cognitiva para comparativo."""
    if not members:
        return 0.0
    total = 0.0
    for idx, task in enumerate(tasks):
        member = members[idx % len(members)]
        total += compute_pair_friction(task, member, config)
    return round(total, 3)
