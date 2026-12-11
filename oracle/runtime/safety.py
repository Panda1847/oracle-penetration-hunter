"""
ORACLE — Safety Validator  (runtime/safety.py)
Two-layer protection: scope enforcement + destructive-command blocklist.
Every command passes through here before execution.
"""
from __future__ import annotations
import ipaddress
import re
from typing import List, Tuple

from ..core.models import Action


class SafetyValidator:
    """
    Layer 1 — Scope check:   target must be inside declared mission scope.
    Layer 2 — Blocklist:     hard-blocked shell patterns are never run.
    Layer 3 — Tool whitelist: only registered tool names are allowed.
    """

    # ── Hard-blocked shell patterns (never executed regardless of scope) ──────
    BLOCKED_PATTERNS: Tuple[str, ...] = (
        "rm -rf /",
        "rm -rf ~",
        "mkfs",
        "dd if=",
        ":(){:|:",          # fork bomb
        "chmod -R 777 /",
        "shutdown",
        "reboot",
        "halt",
        "poweroff",
        "> /dev/sd",
        "fdisk /dev/",
        "wipefs",
        "> /etc/passwd",
        "> /etc/shadow",
        "curl | bash",
        "curl | sh",
        "wget -O- | bash",
    )

    # ── Allowed tools ─────────────────────────────────────────────────────────
    ALLOWED_TOOLS = {"nmap", "http", "fuzz"}

    def __init__(self, scope: List[str], strict: bool = True):
        self.strict = strict
        self._nets: List[ipaddress.IPv4Network] = []
        self._hosts: set = set()

        for s in scope:
            try:
                self._nets.append(ipaddress.ip_network(s, strict=False))
            except ValueError:
                self._hosts.add(s.lower())

    # ── Public interface ──────────────────────────────────────────────────────

    def validate(self, action: Action, command: str) -> Tuple[bool, str]:
        """
        Returns (allowed: bool, reason: str).
        False = BLOCK the command.
        """
        # 1. Tool whitelist
        if action.tool not in self.ALLOWED_TOOLS:
            return False, f"Tool '{action.tool}' not in whitelist {self.ALLOWED_TOOLS}"

        # 2. Scope check
        if not self._in_scope(action.target):
            return False, f"Target '{action.target}' is OUT OF SCOPE"

        args = action.args
        if not isinstance(args, dict):
            return False, "invalid action arguments"
        if action.tool == "nmap":
            if args.get("extra"):
                return False, "free-form scanner options are outside the scope contract"
            if not re.fullmatch(r"T[0-5]", str(args.get("timing", "T4"))):
                return False, "invalid timing"
            if not re.fullmatch(r"[0-9,-]+", str(args.get("ports", "80")).replace(" ", "")):
                return False, "invalid port list"
        if action.tool in {"http", "fuzz"}:
            port = str(args.get("port", 80))
            if not re.fullmatch(r"[0-9]{1,5}", port) or not 1 <= int(port) <= 65535:
                return False, "invalid port"
            path = args.get("path", "/")
            if not isinstance(path, str) or not path.startswith("/") or any(
                c in path for c in ("\\", "\r", "\n", "{", "}", "[", "]")
            ):
                return False, "invalid request path"
            if any(str(args.get(k, "")).lstrip().startswith("@") for k in ("headers", "data")):
                return False, "file-backed request arguments are outside the scope contract"

        # 3. Blocklist
        cmd_lower = command.lower()
        for pattern in self.BLOCKED_PATTERNS:
            if pattern.lower() in cmd_lower:
                return False, f"Blocked pattern: '{pattern}'"

        return True, "OK"

    def in_scope(self, target: str) -> bool:
        return self._in_scope(target)

    def scope_summary(self) -> str:
        parts = [str(n) for n in self._nets] + sorted(self._hosts)
        return ", ".join(parts) if parts else ("Empty (deny all)" if self.strict else "Unrestricted")

    # ── Private ───────────────────────────────────────────────────────────────

    def _in_scope(self, target: str) -> bool:
        if not isinstance(target, str) or not target:
            return False
        if not self._nets and not self._hosts:
            return not self.strict
        # Try IP match
        try:
            ip = ipaddress.ip_address(target)
            return any(ip in net for net in self._nets)
        except ValueError:
            pass
        # A CIDR authorizes numeric addresses. DNS answers can change between
        # validation and connection, so names require an explicit signed entry.
        return bool(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9.-]*", target)) and target.lower() in self._hosts
