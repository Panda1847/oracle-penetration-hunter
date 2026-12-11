"""Validation for advisory AI recommendations."""

from __future__ import annotations

import math
from typing import Any, Dict


class RecommendationValidator:
    """Normalizes best-effort advisor output into a narrow recommendation schema."""

    def validate(self, data: Dict[str, Any], candidates: list | None = None) -> Dict[str, Any] | None:
        if not isinstance(data, dict):
            return None
        if data.get("stop_reason"):
            return None
        action = data.get("action", {})
        if not isinstance(action, dict):
            return None
        tool = action.get("tool")
        target = action.get("target")
        if not tool or not target:
            return None
        allowed = {(candidate.tool, candidate.target) for candidate in candidates or ()}
        if not isinstance(tool, str) or not isinstance(target, str) or (tool, target) not in allowed:
            return None
        try:
            confidence = float(data.get("confidence", 0.0) or 0.0)
        except (TypeError, ValueError):
            return None
        if not math.isfinite(confidence) or not 0.0 <= confidence <= 1.0:
            return None
        validated = {
            "tool": str(tool),
            "target": str(target),
            "reasoning": str(data.get("reasoning", "")),
            "expected": str(data.get("expected", "")),
            "confidence": confidence,
            "prompt_version": str(data.get("prompt_version", "")),
        }
        if isinstance(data.get("council"), dict):
            validated["council"] = dict(data.get("council") or {})
        return validated
