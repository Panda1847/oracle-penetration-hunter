"""Regenerate the README terminal capture from the checked-in offline fixture."""
import re
from pathlib import Path
from tempfile import TemporaryDirectory

from rich.console import Console

from oracle.cli.replay import run


def main():
    console = Console(record=True, width=64, color_system="standard")
    with TemporaryDirectory() as data_dir:
        status = run(["--mission", "sample", "--artifact", "examples/replay.json"],
                     data_dir=Path(data_dir), console=console)
    if status:
        raise SystemExit(status)
    svg = console.export_svg(title="ORACLE | Offline sample replay", unique_id="oracle-sample")
    # Use the local monospace fallback so the capture has no font downloads.
    svg = re.sub(r"@font-face\s*\{[^}]*\}", "", svg)
    lines = (line.rstrip() for line in svg.splitlines())
    Path("docs/assets/replay.svg").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
