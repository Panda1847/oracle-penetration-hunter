# Worker Deployment Guide

Workers expose a small HTTP control surface:

- `GET /health`
- `POST /jobs`

Each worker:

- verifies signed job requests
- requires a locally provisioned `Executor` carrying a verified engagement or explicit lab guard
- rebuilds the command using its locally trusted plugin and checks it before execution
- posts results back to the master callback URL
- can be configured for mTLS using `config/workers.yaml`

## Local Bootstrap

```bash
bash scripts/bootstrap_workers.sh
```

The bootstrap uses a loopback lab guard. Provision a strong worker secret before starting it. A worker with no local guard rejects jobs.

## Security Notes

- shared-secret request signing is enabled by default
- optional mTLS cert/key/CA paths are supported in `config/workers.yaml`
- worker authorization denials stop dispatch. Transport failures can trigger local fallback, which rechecks local authorization.
