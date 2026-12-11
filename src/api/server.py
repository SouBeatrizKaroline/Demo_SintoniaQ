"""Servidor HTTP e API REST do SintoniaQ.

Utiliza FastAPI quando instalado e oferece fallback nativo com `http.server`
da biblioteca nativa do Python para execucao imediata sem dependencias extras.
"""

from __future__ import annotations

import json
from dataclasses import asdict
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict

from ..application.optimize_allocation import (
    get_preset_scenarios,
    report_to_dict,
    run_cognitive_allocation,
)
from ..domain.models import OptimizationConfig, TeamMemberProfile, WorkTask
from ..quantum.qiskit_circuit import QISKIT_AVAILABLE

WEB_DIR = Path(__file__).resolve().parents[2] / "web"


def _optimize_from_payload(payload: Dict[str, Any]) -> Dict[str, Any]:
    scenario_key = payload.get("scenario")
    if scenario_key:
        scenarios = get_preset_scenarios()
        if scenario_key not in scenarios:
            raise ValueError(f"Cenario desconhecido: {scenario_key}")
        tasks, members = scenarios[scenario_key]
    else:
        tasks = [WorkTask(**item) for item in payload.get("tasks", [])]
        members = [TeamMemberProfile(**item) for item in payload.get("members", [])]

    layers = int(payload.get("qaoa_layers", 2))
    config = OptimizationConfig(qaoa_layers=max(1, min(layers, 4)))
    report = run_cognitive_allocation(tasks=tasks, members=members, config=config)
    return report_to_dict(report)


def create_fastapi_app() -> Any:
    """Cria instancia FastAPI pronta para execucao com Uvicorn."""
    from fastapi import FastAPI, HTTPException  # type: ignore
    from fastapi.staticfiles import StaticFiles  # type: ignore

    app = FastAPI(
        title="SintoniaQ API",
        description="Motor de otimizacao quantica com IBM Qiskit (QAOA/QUBO) para protecao cognitiva.",
        version="1.0.0",
    )

    @app.get("/api/health")
    def health() -> dict:
        return {
            "status": "ok",
            "qiskit_available": QISKIT_AVAILABLE,
        }

    @app.get("/api/scenarios")
    def scenarios() -> dict:
        presets = get_preset_scenarios()
        return {
            name: {
                "tasks": [asdict(t) for t in pair[0]],
                "members": [asdict(m) for m in pair[1]],
            }
            for name, pair in presets.items()
        }

    @app.post("/api/optimize")
    def optimize(payload: Dict[str, Any]) -> dict:
        try:
            return _optimize_from_payload(payload)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    if WEB_DIR.exists():
        app.mount("/", StaticFiles(directory=str(WEB_DIR), html=True), name="web")

    return app


def run_stdlib_server(host: str = "127.0.0.1", port: int = 8000) -> None:
    """Inicia servidor HTTP local usando apenas a biblioteca nativa."""

    class Handler(SimpleHTTPRequestHandler):
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            super().__init__(*args, directory=str(WEB_DIR), **kwargs)

        def _send_json(self, data: dict, status: int = 200) -> None:
            raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self) -> None:
            if self.path == "/api/health":
                self._send_json({"status": "ok", "qiskit_available": QISKIT_AVAILABLE})
                return
            if self.path == "/api/scenarios":
                presets = get_preset_scenarios()
                body = {
                    name: {
                        "tasks": [asdict(t) for t in pair[0]],
                        "members": [asdict(m) for m in pair[1]],
                    }
                    for name, pair in presets.items()
                }
                self._send_json(body)
                return
            super().do_GET()

        def do_POST(self) -> None:
            if self.path != "/api/optimize":
                self._send_json({"error": "Rota nao encontrada"}, status=404)
                return
            length = int(self.headers.get("Content-Length", "0"))
            raw_body = self.rfile.read(length)
            try:
                payload = json.loads(raw_body.decode("utf-8") or "{}")
                result = _optimize_from_payload(payload)
                self._send_json(result, status=200)
            except Exception as exc:
                self._send_json({"error": str(exc)}, status=400)

    server = ThreadingHTTPServer((host, port), Handler)
    print(f"SintoniaQ ativo em http://{host}:{port}")
    server.serve_forever()


if __name__ == "__main__":
    run_stdlib_server()
