# CLI and Python interfaces

Run `python -m oracle --help` for supported flags. Use `python -m oracle replay --help` to inspect saved evidence.

| Operation | Interface |
| --- | --- |
| Simulated demo | `python -m oracle --demo` |
| Inspect the included fixture | `python -m oracle replay --mission sample --artifact examples/replay.json` |
| Loopback mission | `python -m oracle --lab --mission-name lab-baseline` |
| Signed mission | Supply `--engagement` with the signed JSON envelope and a trusted Ed25519 public key. See the [launch example](../README.md#signed-engagement-mode). |
| List installed plugins | `python -m oracle --list-plugins` |

The CLI pins lab scope to loopback and derives signed scope from the verified record. The deprecated mission flag `--scope` grants no authority. The offline issuer uses a separate `--scope` option to populate the record before signing.

## Check scope from Python

```python
from core.policy.scope_guard import ScopeGuard

guard = ScopeGuard.for_lab()
assert guard.in_scope("127.0.0.1")
assert not guard.in_scope("192.0.2.10")
```

For signed records, construct `security.engagement.EngagementVerifier.from_file(trusted_key_path)` and pass it to `ScopeGuard.from_engagement(envelope_path, verifier=verifier)`. See the [plugin SDK](plugin_sdk.md) and [trust boundaries](security.md) before integrating an executor.
