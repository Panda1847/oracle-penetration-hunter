# API Reference

ORACLE can be used as a CLI tool or imported as a Python library for custom
automation.

## CLI Usage (Current)

ORACLE's current interface is a single flag-based invocation rather than subcommands:

```bash
python3 -m oracle \
  --scope <host> [<host> ...] \
  --mission-name <name> \
  --objective "<free-text mission objective>" \
  --profile normal \
  --max-iter <n> \
  --web --web-port 8088 \
  --report \
  --audit-log
```

| Flag | Description |
|---|---|
| `--scope` | One or more in-scope hosts/IPs for this mission |
| `--mission-name` | Human-readable identifier for this run |
| `--objective` | Free-text description of what the mission should accomplish |
| `--profile` | Execution profile (e.g. `normal`) controlling pacing/aggressiveness |
| `--max-iter` | Maximum planner iterations before the mission stops |
| `--web` / `--web-port` | Enable the live Control Plane dashboard on the given port |
| `--report` | Generate the Markdown + HTML executive summary on completion |
| `--audit-log` | Write a full audit log of mission actions and decisions |

Run `python3 -m oracle --help` for the complete, authoritative flag list.

The command-line interface is intentionally flag-based in the current release. Run `python3 -m oracle --help` for the authoritative option list.

## Python API

```python
from oracle.core.mission import Mission
from oracle.core.scope import Scope

scope = Scope.from_file("auth/scope.yaml")
mission = Mission(name="recon-baseline", scope=scope)

mission.add_module("reconnaissance.passive_dns")
mission.add_module("scanning.service_scan")

results = mission.run()
print(results.evidence_graph.summary())
```

## Extending ORACLE

To add a custom module, implement the `OracleModule` interface (see
[ARCHITECTURE.md](ARCHITECTURE.md#module-interface)) and register it:

```python
from oracle.core.registry import register_module

@register_module("reconnaissance.my_custom_recon")
class MyCustomRecon:
    name = "my_custom_recon"
    requires = []

    def run(self, target, context):
        ...
        return findings
```

This reference covers the currently supported CLI and extension points. Keep examples aligned with the installed release and validate custom integrations in an authorized lab.
