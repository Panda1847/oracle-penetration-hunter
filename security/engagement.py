"""Signed engagement records — the contract-gating layer in front of ScopeGuard.

Design intent
-------------
A Mission's `scope` must never be operator-typed free text for anything but
loopback/lab targets. For any real engagement, scope is *derived* from a
signed EngagementRecord: a small, canonical document (client, contract id,
authorized targets, start/end window) signed with an Ed25519 private key
that lives outside the ORACLE runtime entirely (ops/legal custody, a
hardware key, whatever your process requires — this module doesn't care).

ORACLE only ever holds the *public* key. That asymmetry is the whole point:
the runtime that executes the mission must be structurally unable to also
be the runtime that authorizes it. A shared-secret (HMAC) scheme fails this
property, since whoever can verify can also forge — which is why this does
not reuse security/signer.py's CommandSigner.

Nothing here executes anything. This module answers exactly one question:
"is there a currently-valid, signed authorization for this scope, issued by
someone who holds the authority key?" Everything downstream (ScopeGuard,
the policy engine, the audit chain) is unchanged and still enforces target
matching the way it always has — this just changes *where the scope list is
allowed to come from*.
"""

from __future__ import annotations

import json
import math
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from cryptography.exceptions import InvalidSignature, UnsupportedAlgorithm
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import load_pem_public_key


class EngagementError(Exception):
    """Raised for any invalid, expired, or unsigned engagement record."""


@dataclass(frozen=True)
class EngagementRecord:
    """The canonical, signable payload. Immutable by construction."""

    contract_id: str
    client: str
    authorized_scope: list[str] | tuple[str, ...]
    not_before: float
    not_after: float
    issued_by: str
    max_profile: str = "normal"  # ceiling on mission.profile: stealth|normal|aggressive
    notes: str = ""
    issued_at: float = field(default_factory=lambda: time.time())

    def canonical_bytes(self) -> bytes:
        # Sort keys, fixed separators: signature must be stable regardless
        # of dict ordering or whitespace.
        payload = {
            "contract_id": self.contract_id,
            "client": self.client,
            "authorized_scope": sorted(self.authorized_scope),
            "not_before": self.not_before,
            "not_after": self.not_after,
            "issued_by": self.issued_by,
            "max_profile": self.max_profile,
            "notes": self.notes,
            "issued_at": self.issued_at,
        }
        return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")

    def is_active(self, *, now: float | None = None) -> bool:
        now = time.time() if now is None else now
        return self.not_before <= now <= self.not_after

    def to_dict(self) -> dict[str, Any]:
        return json.loads(self.canonical_bytes())


class EngagementVerifier:
    """Verifies signed engagement artifacts against a trusted public key.

    Holds only a public key. Cannot sign, cannot forge, cannot mint new
    valid engagements under any code path — by construction, not by policy.
    """

    def __init__(
        self,
        public_key_pem: bytes,
        *,
        revoked_contract_ids: "set[str] | frozenset[str] | None" = None,
    ):
        try:
            key = load_pem_public_key(public_key_pem)
        except (ValueError, TypeError, UnsupportedAlgorithm) as exc:
            raise EngagementError("expected an Ed25519 public key in PEM format") from exc
        if not isinstance(key, Ed25519PublicKey):
            raise EngagementError("engagement verification requires an Ed25519 public key")
        self._public_key = key
        self._revoked = frozenset(revoked_contract_ids or ())
        self._revocation_file: Path | None = None

    @classmethod
    def from_file(
        cls,
        path: str | Path,
        *,
        revocation_file: str | Path | None = None,
    ) -> "EngagementVerifier":
        verifier = cls(Path(path).read_bytes())
        if revocation_file is not None:
            verifier._revocation_file = Path(revocation_file)
            load_revoked_contract_ids(verifier._revocation_file)
        return verifier

    def check_active(self, record: EngagementRecord) -> None:
        revoked = self._revoked
        if self._revocation_file is not None:
            revoked = revoked | load_revoked_contract_ids(self._revocation_file)
        if record.contract_id in revoked:
            raise EngagementError(f"engagement {record.contract_id!r} has been revoked by the authority")
        now = time.time()
        if now < record.not_before:
            raise EngagementError(f"engagement {record.contract_id!r} is not yet active")
        if now > record.not_after:
            raise EngagementError(f"engagement {record.contract_id!r} has expired")

    def verify(self, artifact: dict[str, Any]) -> EngagementRecord:
        """Verify signature + validity window. Raises EngagementError on any failure.

        This is deliberately fail-closed: any structural problem, expired
        window, or bad signature raises rather than returning a boolean, so
        a caller can't accidentally `if verify(...):` past a truthy
        exception object or otherwise treat "unverified" as "verified".
        """
        try:
            if set(artifact) != {"record", "signature"}:
                raise ValueError("expected record and signature")
            raw = artifact["record"]
            if not isinstance(raw, dict) or set(raw) != set(EngagementRecord.__dataclass_fields__):
                raise ValueError("invalid signed record fields")
            for field_name in ("contract_id", "client", "issued_by"):
                if not isinstance(raw[field_name], str) or not raw[field_name].strip():
                    raise ValueError(f"missing {field_name}")
            scope = raw["authorized_scope"]
            if not isinstance(scope, list) or not scope or not all(
                isinstance(item, str) and item and item == item.strip() for item in scope
            ):
                raise ValueError("invalid authorized scope")
            if raw["max_profile"] not in ("stealth", "normal", "aggressive"):
                raise ValueError("unknown profile")
            if not isinstance(raw["notes"], str):
                raise ValueError("invalid notes")
            for field_name in ("not_before", "not_after", "issued_at"):
                value = raw[field_name]
                if type(value) not in (int, float) or not math.isfinite(value):
                    raise ValueError(f"invalid timestamp {field_name}")
            record = EngagementRecord(**{**raw, "authorized_scope": tuple(scope)})
            signature = bytes.fromhex(artifact["signature"])
        except (KeyError, TypeError, ValueError, OverflowError) as exc:
            raise EngagementError(f"malformed engagement artifact: {exc}") from exc

        try:
            self._public_key.verify(signature, record.canonical_bytes())
        except InvalidSignature as exc:
            raise EngagementError(
                f"signature verification failed for contract {record.contract_id!r} "
                "— record does not match a signature issued by the trusted authority key"
            ) from exc

        self.check_active(record)
        return record

    def verify_file(self, path: str | Path) -> EngagementRecord:
        try:
            artifact = json.loads(Path(path).read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise EngagementError(f"cannot read engagement envelope: {exc}") from exc
        return self.verify(artifact)


def load_revoked_contract_ids(path: str | Path) -> frozenset[str]:
    """Read a revocation list: one contract_id per line, '#' comments allowed.

    A missing or unreadable configured file raises
    EngagementError, so a broken revocation list fails closed instead of
    silently allowing revoked contracts through.
    """
    p = Path(path)
    try:
        text = p.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise EngagementError(f"cannot read revocation list {str(p)!r}: {exc}") from exc
    ids = set()
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if line:
            ids.add(line)
    return frozenset(ids)
