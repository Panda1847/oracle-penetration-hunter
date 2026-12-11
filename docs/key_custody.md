# ORACLE key custody runbook

The engagement authority private key must never be present on a host that runs ORACLE. Only the public verification key (`authority.pub`) is deployed to ORACLE hosts. Keep the private key in an offline, access-controlled authority system.

## Rotation
1. Generate a new authority keypair in the authority system.
2. Publish the new `authority.pub` through approved configuration management.
3. Verify a test engagement with the new key before issuing production contracts.
4. Retire the old public key only after contracts signed by it have expired or been revoked.

## Revocation
Set `ORACLE_ENGAGEMENT_REVOCATIONS` to the revocation file path. Add one contract ID per line. File loading fails closed when the configured file is missing or unreadable. The guard rechecks the file before each action. Stop already running processes if immediate cancellation is required. Preserve the revocation file as an audited change.

## Migration

The CLI’s existing Ed25519 envelopes from the offline issuer remain supported. Both verifier import paths accept the same `record` and hex `signature` envelope. Retire flat HMAC contracts and obtain fresh Ed25519 signatures from the offline authority. Signing helpers now live in `scripts.issue_engagement`. Configure the runtime with independently provisioned public key material.
