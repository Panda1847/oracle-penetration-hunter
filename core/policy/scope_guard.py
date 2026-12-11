"""Authorize declared action targets from a signed engagement or explicit loopback lab."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from oracle.runtime.safety import SafetyValidator
from security.engagement import EngagementError, EngagementRecord, EngagementVerifier

_LOOPBACK_SCOPE = ["localhost", "127.0.0.1", "::1"]


class ScopeGuard:
    """Compatibility wrapper around the existing safety validator, now
    contract-gated: construct via from_engagement() or for_lab(), not
    directly.
    """

    def __init__(self, *args, **kwargs):
        raise EngagementError(
            "ScopeGuard cannot be constructed directly. Use from_engagement() or for_lab()."
        )

    @classmethod
    def from_engagement(
        cls,
        artifact: dict[str, Any] | str | Path,
        *,
        verifier: EngagementVerifier,
        requested_profile: str = "normal",
    ) -> "ScopeGuard":
        """The only supported path to a live-target ScopeGuard.

        `artifact` is either the parsed signed-engagement dict, or a path
        to one on disk. Raises EngagementError (not a bool, not None) on
        any expired/unsigned/malformed/mismatched-profile engagement, so a
        caller can't accidentally proceed past a failed check.
        """
        if not isinstance(verifier, EngagementVerifier):
            raise EngagementError("a trusted Ed25519 verifier is required")
        if isinstance(artifact, (str, Path)):
            record = verifier.verify_file(artifact)
        else:
            record = verifier.verify(artifact)

        _PROFILE_CEILING = {"stealth": 0, "normal": 1, "aggressive": 2}
        if requested_profile not in _PROFILE_CEILING:
            raise EngagementError("unknown requested profile")
        allowed = _PROFILE_CEILING[record.max_profile]
        requested = _PROFILE_CEILING[requested_profile]
        if requested > allowed:
            raise EngagementError(
                f"mission profile {requested_profile!r} exceeds the profile "
                f"authorized by contract {record.contract_id!r} "
                f"(ceiling: {record.max_profile!r})"
            )

        guard = object.__new__(cls)
        guard.validator = SafetyValidator(record.authorized_scope)
        guard._verifier = verifier
        guard.engagement = record
        return guard

    @classmethod
    def for_lab(cls) -> "ScopeGuard":
        """Explicit, loopback-only, no-contract-required scope for local
        lab/demo use. Cannot be pointed at a live target — construction
        always pins scope to loopback regardless of what's passed in.
        """
        guard = object.__new__(cls)
        guard.validator = SafetyValidator(_LOOPBACK_SCOPE)
        guard.engagement = None
        return guard

    def validate(self, action, command: str):
        if self.engagement is not None:
            try:
                self._verifier.check_active(self.engagement)
            except EngagementError as exc:
                return False, str(exc)
        return self.validator.validate(action, command)

    def in_scope(self, target: str) -> bool:
        if self.engagement is not None:
            try:
                self._verifier.check_active(self.engagement)
            except EngagementError:
                return False
        return self.validator.in_scope(target)

    def scope_summary(self) -> str:
        return self.validator.scope_summary()

    def engagement_summary(self) -> str:
        if self.engagement is None:
            return "no engagement on file (lab/loopback-only mode)"
        rec = self.engagement
        return (
            f"contract {rec.contract_id} — client {rec.client!r} — "
            f"authorized {rec.not_before:.0f}..{rec.not_after:.0f} — "
            f"issued_by {rec.issued_by!r} — max_profile {rec.max_profile}"
        )
