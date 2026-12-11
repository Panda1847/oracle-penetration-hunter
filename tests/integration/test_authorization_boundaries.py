"""Exercise denial paths with inert data and no target traffic."""
import json
import urllib.error
import urllib.request

import pytest

from core.ai.response_validator import RecommendationValidator
from core.policy.scope_guard import ScopeGuard
from oracle.core.models import Action
from oracle.runtime.executor import Executor
from security.engagement import EngagementError
from workers.agent import WorkerAgent
from workers.result_callback import ResultCallbackServer


def test_empty_candidate_set_cannot_authorize_advisory_action():
    response = {"action": {"tool": "http", "target": "127.0.0.1"}, "confidence": 1}
    assert RecommendationValidator().validate(response, []) is None


def test_direct_executor_requires_guard_and_checks_command(registry, monkeypatch):
    def unexpected_execution(*args):
        pytest.fail("denied action reached process execution")

    monkeypatch.setattr(Executor, "_execute_command", unexpected_execution)
    action = Action("http", "127.0.0.1", {})
    assert Executor(registry).run(action).quarantined
    executor = Executor(registry, scope_guard=ScopeGuard.for_lab())
    assert executor.run(Action("http", "192.0.2.1", {})).quarantined
    assert executor.run(action, expected_command="unrelated").quarantined
    with pytest.raises(EngagementError):
        ScopeGuard(["192.0.2.1"], _authorized=True)


@pytest.mark.parametrize(("tool", "args"), [
    ("nmap", {"extra": "unexpected"}),
    ("http", {"port": "invalid"}),
    ("http", {"path": "relative"}),
])
def test_lab_guard_rejects_ambiguous_arguments(tool, args):
    assert not ScopeGuard.for_lab().validate(Action(tool, "localhost", args), "")[0]


def test_plugin_result_cannot_reassign_evidence_target(registry, monkeypatch, graph):
    action = Action("http", "127.0.0.1", {})
    plugin = registry.get("http")
    monkeypatch.setattr(plugin, "parse", lambda *_: {
        "status": "ok", "data": {"status_code": 200}, "error": "", "_target": "192.0.2.1"
    })
    result = Executor(registry).build_action_result(action, "fixture", "", "", 0, 0)
    graph.ingest_result(result)
    assert set(graph.hosts) == {action.target}
    monkeypatch.setattr(plugin, "parse", lambda *_: {"status": [], "data": {}, "error": ""})
    invalid = Executor(registry).build_action_result(action, "fixture", "", "", 0, 0)
    assert invalid.quarantined
    assert graph.ingest_result(invalid) == []


def post_status(url, payload, headers):
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=3) as response:
            return response.status
    except urllib.error.HTTPError as exc:
        return exc.code


def test_callback_requires_auth_and_single_outstanding_job():
    callbacks = ResultCallbackServer(shared_secret="callback-test-secret-for-fixtures")
    callbacks.start()
    try:
        data = {"job_id": "test-job", "worker_id": "expected", "returncode": 0}
        url = callbacks.callback_url
        headers = callbacks.auth.sign(data)
        assert post_status(url, data, headers) == 403
        with callbacks.expect("test-job", "expected"):
            assert post_status(url, data, {}) == 403
            wrong = {**data, "worker_id": "other"}
            assert post_status(url, wrong, callbacks.auth.sign(wrong)) == 403
            assert post_status(url, data, headers) == 200
            assert post_status(url, data, headers) == 403
            assert callbacks.wait_for("test-job", 0) == data
        assert post_status(url, data, headers) == 403
    finally:
        callbacks.stop()


def test_worker_denies_signed_job_outside_its_own_guard(registry, monkeypatch):
    executor = Executor(registry, scope_guard=ScopeGuard.for_lab())
    worker = WorkerAgent("fixture", ["http"], shared_secret="worker-test-secret-for-fixtures",
                         executor=executor)
    monkeypatch.setattr(worker, "_execute_and_callback", lambda *_: pytest.fail("job executed"))
    worker.start()
    try:
        payload = {"tool": "http", "target": "192.0.2.1", "command": "fixture", "timeout_seconds": 1}
        assert post_status(worker.endpoint + "/jobs", payload, worker.auth.sign(payload)) == 403
    finally:
        worker.stop()
