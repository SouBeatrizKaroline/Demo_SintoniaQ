# SintoniaQ

Motor de engenharia de software e computacao quantica baseado em **IBM Qiskit (QAOA / QUBO)** para alocacao de demandas e protecao de carga cognitiva em equipes neurodiversas.

## Visao Geral

Distribuir tarefas, reunioes e blocos de foco profundo em equipes com diferentes estilos de comunicacao e um problema de otimizacao combinatoria multi-restricao (NP-dificil). Alocacoes sequenciais ignoram o custo de troca de contexto, a sensibilidade a demandas ambiguas e o limite diario de energia cognitiva.

O **SintoniaQ** modela essa alocacao como um problema **QUBO** (*Quadratic Unconstrained Binary Optimization*), converte a matriz analiticamente em um **Hamiltoniano de Ising** e otimiza a distribuicao usando o algoritmo **QAOA** (*Quantum Approximate Optimization Algorithm*) com **IBM Qiskit 1.x**. Tambem inclui benchmark contra o estado fundamental exato (razao de aproximacao), simulacao de ruido **NISQ**, notebook Jupyter pronto para **IBM Quantum / Colab** e exportacao em **OpenQASM 3.0**.

## Privacidade por Design (LGPD)

Nenhum dado clinico, diagnostico ou informacao medica e coletado ou armazenado. O modelo trabalha exclusivamente com parametros operacionais de rotina:
- Canal preferencial de comunicacao (texto assincrono, alinhamento sincrono curto ou checklist visual).
- Orcamento cognitivo diario.
- Afinidade com blocos de foco profundo.
- Sensibilidade a demandas sem criterio objetivo.

## Arquitetura do Projeto

```text
src/
  domain/
    models.py                    # Dataclasses imutaveis de dominio (sem dados clinicos)
    qubo_formulator.py           # Matriz QUBO, conversao Ising e metricas operacionais
  quantum/
    qiskit_circuit.py            # Circuito QAOA em IBM Qiskit 1.x, OpenQASM 3.0 e IBM Runtime
    qaoa_solver.py               # Solver variacional QAOA (Qiskit Statevector + fallback exato NumPy)
    benchmarks.py                # Benchmark exato (razao de aproximacao) e ruido NISQ / Qiskit Aer
  application/
    optimize_allocation.py       # Caso de uso principal e cenarios (Tecnologia, Financeiro, Operacoes)
  api/
    server.py                    # API REST (FastAPI + fallback nativo http.server)
web/
  index.html                     # Laboratorio interativo acessivel com barra de conforto sensorial
  styles.css                     # Modo Calmo, Alto Contraste WCAG AAA, Modo Noturno e Fonte 100%/120%
  app.js                         # Simulador QAOA, ruido NISQ, curva de convergencia SVG e export JSON
notebooks/
  SintoniaQ_IBM_Qiskit_Lab.ipynb # Notebook interativo pronto para IBM Qiskit / Google Colab
examples/
  run_qiskit_demo.py             # Demonstracao executavel em linha de comando
docs/
  ARQUITETURA_QUANTICA.md        # Derivacao matematica QUBO -> Ising -> QAOA e escalabilidade
tests/
  test_sintoniaq.py              # 8 testes unitarios (QUBO/Ising, QAOA, benchmark, ruido NISQ e LGPD)
```

## Como Executar

### 1. Executar demonstracao em linha de comando

```bash
python3 examples/run_qiskit_demo.py
```

### 2. Executar testes automatizados

```bash
python3 -m unittest discover -s tests -v
```

### 3. Iniciar interface web e API localmente

```bash
python3 -m src.api.server
```

Acesse `http://127.0.0.1:8000` no navegador.

### 4. Executar com IBM Qiskit 1.x e IBM Quantum Runtime

```bash
pip install -r requirements.txt
```

Quando o pacote `qiskit` esta instalado no ambiente, o motor seleciona automaticamente o backend `qiskit-statevector`, disponibiliza `build_qiskit_aer_noise_model` (`qiskit-aer`) e oferece `submit_to_ibm_quantum_runtime` (`SamplerV2`) para envio a processadores reais da IBM.

## Licenca

Distribuido sob licenca MIT. Consulte o arquivo `LICENSE`.
