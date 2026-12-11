# Configuration

The CLI reads repository defaults in `config/` and accepts a local TOML file at `~/.oracle/config.toml` or the path given by `--config`.

```toml
[oracle]
profile = "normal"
web_port = 5000
online_cve = false
```

Choose mission authorization at launch. Use `--lab` for loopback or `--engagement` for a signed envelope. Configure the trusted PEM path with `ORACLE_ENGAGEMENT_PUBKEY` or `--engagement-pubkey`. A provisioned environment key takes precedence. Set `ORACLE_ENGAGEMENT_REVOCATIONS` to a readable file of revoked contract IDs. A configured missing file blocks verification.

See [key custody](key_custody.md) for rotation and [the CLI reference](API.md) for examples.
