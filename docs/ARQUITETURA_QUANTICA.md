# Arquitetura Quantica e Engenharia de Software do SintoniaQ

## 1. Separacao de Camadas (Clean Architecture)

O repositorio segue separacao estrita entre dominio matematico, camada quantica, aplicacao e interfaces:

1. **Dominio (`src/domain/`)**: define modelos imutaveis (`TeamMemberProfile`, `WorkTask`, `IsingHamiltonian`) e a transformacao analitica QUBO para Ising, sem acoplamento com frameworks web ou SDKs quanticos.
2. **Camada Quantica (`src/quantum/`)**: encapsula o **IBM Qiskit 1.x** (`QuantumCircuit`, `SparsePauliOp`, `Statevector`), o exportador **OpenQASM 3.0**, o adaptador `qiskit-ibm-runtime` (`SamplerV2`) e o simulador exato de vetor de estado em NumPy para ambientes leves.
3. **Aplicacao (`src/application/`)**: orquestra a execucao ponta a ponta (`run_cognitive_allocation`), calcula o comparativo frente a distribuicao sequencial e entrega cenarios multissetoriais.
4. **Interfaces (`src/api/` e `web/`)**: expoe endpoints REST (`/api/health`, `/api/scenarios`, `/api/optimize`) e um laboratorio web acessivel sem tela de login.

## 2. Formulacao Matematica QUBO para Ising

Cada variavel binaria $x_{t, m} \in \{0, 1\}$ indica se a tarefa $t$ e atribuida ao integrante $m$. A funcao de energia a minimizar e:

$$E(x) = \sum_{t, m} c_{t, m} x_{t, m} + P_{\text{cov}} \sum_t \left(\sum_m x_{t, m} - 1\right)^2 + \sum_m \sum_{t_1 < t_2} P_{\text{ov}}(m, t_1, t_2) x_{t_1, m} x_{t_2, m}$$

Onde:
- $c_{t, m}$ mede a friccao operacional (alinhamento de canal, impacto de baixa objetividade, foco profundo e razao de capacidade).
- $P_{\text{cov}}$ garante cobertura exata de cada tarefa por exatamente uma pessoa.
- $P_{\text{ov}}$ penaliza sobrecarga cognitiva combinada e fragmentacao entre tarefas de foco profundo e reunioes sincronas.

Aplicando a substituicao $x_i = \frac{1 - Z_i}{2}$ com autovalores $Z_i \in \{+1, -1\}$, obtemos o Hamiltoniano de Ising exato:

$$H_C = \sum_i h_i Z_i + \sum_{i < j} J_{ij} Z_i Z_j + \text{offset}$$

A equivalencia exata $E_{\text{QUBO}}(x) = E_{\text{Ising}}(z)$ para todos os $2^n$ estados computacionais e validada automaticamente na suite de testes unitarios.

## 3. Circuito Variacional QAOA (IBM Qiskit 1.x)

O circuito prepara superposicao uniforme $|+\rangle^{\otimes n}$ com portas Hadamard ($H$) e aplica $p$ camadas alternadas:

$$|\psi(\vec{\gamma}, \vec{\beta})\rangle = \prod_{l=1}^{p} e^{-i \beta_l \sum_q X_q} e^{-i \gamma_l H_C} |+\rangle^{\otimes n}$$

- Termos lineares $h_i Z_i$ sao implementados via portas $R_Z(2 \gamma h_i)$.
- Termos quadraticos $J_{ij} Z_i Z_j$ sao implementados via portas $R_{ZZ}(2 \gamma J_{ij})$ (decompostas em `cx`, `rz`, `cx` no OpenQASM 3.0).
- O misturador $\sum_q X_q$ e implementado via $R_X(2 \beta)$ em todos os qubits.
- O otimizador classico COBYLA ajusta $(\vec{\gamma}, \vec{\beta})$ minimizando $\langle \psi | H_C | \psi \rangle$.

## 4. Caminho de Escalabilidade para Hardware Real

- **Ate 12 qubits (equipes de 3 a 4 pessoas por ciclo)**: execucao exata instantanea via `qiskit-statevector` ou navegador.
- **De 20 a 100+ qubits (departamentos inteiros)**: envio do circuito transpilado (`generate_preset_pass_manager`, `optimization_level=2`) para processadores IBM Quantum Heron/Eagle via `SamplerV2` no `qiskit-ibm-runtime`, utilizando decomposicao por blocos de squads para manter profundidade reduzida.
