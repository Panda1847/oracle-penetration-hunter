# FAQ

**Is ORACLE a replacement for Metasploit / Burp Suite / Nmap?**
No — ORACLE orchestrates and augments your existing toolchain rather than
replacing it. It handles mission state, scope enforcement, evidence
tracking, and AI-assisted triage around the tools you already trust.

**Is it legal to use ORACLE?**
ORACLE itself is legal open-source software. Whether *your use* of it is
legal depends entirely on whether you have explicit authorization to test
the target. See [Responsible Use](../README.md#security-model) and
[SECURITY.md](../SECURITY.md).

**Does the AI advisory layer take actions automatically?**
The advisor recommends an existing candidate. The mission manager can execute eligible actions automatically. Approval requirements depend on the action and policy. See the [threat model](security.md).

**Can I try it without an internet connection or cloud account?**

After installing dependencies, inspect the included [replay fixture](../README.md#inspect-a-replay-offline). For a simulated mission, use `python -m oracle --demo`. Set `ORACLE_AI_BACKEND=deterministic` to select the local deterministic advisor.

**What platforms are tested?**

CI runs the Python suite on Ubuntu with Python 3.11 and 3.12. Installed tool availability varies by platform.

**How is this different from just writing my own scripts?**
Scope enforcement and the evidence graph are the core value — most
homegrown recon scripts don't track findings in a structured, reproducible
way, which makes reporting slow and error-prone. ORACLE gives you that
structure without giving up the flexibility of your own tooling underneath.

**I found a bug. Where do I report it?**
Open an issue using the [bug report template](../.github/ISSUE_TEMPLATE/bug_report.md).
For security vulnerabilities in ORACLE itself, see [SECURITY.md](../SECURITY.md).

**Can I contribute a new module?**
Yes — see [CONTRIBUTING.md](../CONTRIBUTING.md).
