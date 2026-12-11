"""Local worker adapter that executes through the current executor/runtime."""

from __future__ import annotations



class LocalWorker:
    """Fallback worker living in the master process."""

    def __init__(self, executor, worker_id: str = "local-node"):
        self.executor = executor
        self.worker_id = worker_id
        self.capabilities = ["*"]

    def execute(self, action, command: str):
        result = self.executor.run(action, expected_command=command)
        result.parsed["_worker_id"] = self.worker_id
        return result
