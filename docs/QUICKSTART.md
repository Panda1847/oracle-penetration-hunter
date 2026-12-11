# Quick start

After [installation](INSTALLATION.md), inspect a sample mission from the repository root.

```bash
python -m oracle replay --mission sample --artifact examples/replay.json
```

The summary shows the before and after counts and the recorded decision source. Add `--json` to inspect the fixture. For a simulated timeline, run `python -m oracle --demo`.

To start a loopback mission, select `--lab`. For other targets, obtain a signed engagement and install the trusted public key independently. [Mission launch examples](../README.md#authorized-mission-launch).
