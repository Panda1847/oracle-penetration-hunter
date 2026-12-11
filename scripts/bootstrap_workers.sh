#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

python3 - <<'PY'
from core.policy.scope_guard import ScopeGuard
from oracle.cli.main import build_registry
from oracle.runtime.executor import Executor
from workers.agent import WorkerAgent

executor = Executor(build_registry(), scope_guard=ScopeGuard.for_lab())
agent = WorkerAgent(worker_id="local-bootstrap", capabilities=["nmap", "http", "fuzz"], executor=executor)
agent.start()
print(agent.endpoint)
try:
    input("Worker running. Press Enter to stop...\n")
finally:
    agent.stop()
PY
