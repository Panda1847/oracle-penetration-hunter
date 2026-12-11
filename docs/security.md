# Mission authorization threat model

The assets are the authority private key, mission scope, operator decisions and the provenance of recorded evidence. Inputs cross different trust boundaries as they move from a signed engagement to a worker result.

| Boundary | Control and limits | Regression evidence |
| --- | --- | --- |
| Offline authority → CLI | The verifier checks the Ed25519 envelope, validity window, configured revocations and profile ceiling. Launch trusts the independently provisioned PEM. The process owner controls its configuration. | [Engagement and CLI tests](../tests/unit/test_engagement.py) |
| Planner and model → action | A recommendation must name an existing tool and target with finite confidence. The manager applies approval rules. The executor checks the declared target and the command built by the local plugin. | [Advisor tests](../tests/unit/test_ai_advisor_upgrade.py), [execution denials](../tests/integration/test_authorization_boundaries.py) |
| Plugin and worker output → graph | The parser validates result shape. Invalid results are quarantined. The dispatched action supplies the evidence target. A valid observation can still be factually false. | [Parse, ingestion and provenance tests](../tests/integration/test_authorization_boundaries.py) |
| Python caller → executor | Public action execution requires a local scope guard. Lab scope contains localhost, 127.0.0.1 and ::1. CIDR entries match numeric addresses. Hostnames require an explicit entry. Each action check also evaluates contract expiry. | [Direct execution tests](../tests/integration/test_authorization_boundaries.py), [scope tests](../tests/test_safety.py) |
| Dispatcher → worker → callback | The worker requires a signed request, local guard and matching local plugin command. A callback must match an outstanding job and its assigned worker ID, and is accepted once. A fleet-wide HMAC key gives each holder the ability to impersonate another holder. | [Transport integration](../tests/integration/test_worker_dispatcher.py), [callback and worker denials](../tests/integration/test_authorization_boundaries.py) |
| Browser → API | Gateway preflight checks authentication and lab scope. Its response describes a proposed mission. It has no execution step. | [Gateway request tests](../tests/integration/test_control_plane_gateway.py) |

## Deployment assumptions

Installed Python plugins execute as trusted host code when loaded or called. A guard cannot confine code with the process’s own permissions. The Go command/session services, local subprocess interfaces, installed tool configuration, resolver and network are also trusted. Restrict access to runtime listeners and control egress independently if network destination containment is required. A hostname grant trusts the host’s resolver. The guard checks a declared target, while network egress controls govern packets.

The authority private key belongs on a separate signing host. Set the verifier PEM through protected deployment configuration. Each new action rechecks the validity window and configured revocations. An already running process can continue until stopped or timed out.

Local fallback rechecks its own authorization. After a lost acknowledgement or callback, an operation may already have run remotely. Callback correlation does not guarantee exactly-once job execution. The worker transport assumes trusted peers that protect their shared secret and callback destinations.

## Verification

Run the linked tests with pytest. The CI workflow publishes per-version JUnit and coverage XML plus a measured Python line coverage summary. The suite exercises rejection paths with fixtures and local transports. It provides regression evidence for these checks. It does not certify a deployment or provide a network sandbox.
