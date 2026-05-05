from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Optional

UNIT_TEMPLATE = """[Unit]
Description=Shhh-laude — auto-mute other mics while Claude Code's voice is recording
After=default.target

[Service]
Type=simple
ExecStart={binary} daemon
Restart=on-failure
RestartSec=3

[Install]
WantedBy=default.target
"""

SERVICE_NAME = "shhh-laude.service"
UNIT_PATH = Path(f"~/.config/systemd/user/{SERVICE_NAME}")


def install() -> int:
    binary = _find_binary()
    if binary is None:
        print(
            "shhh-laude: cannot find the shhh-laude binary on PATH.\n"
            "Install with `pip install --user .` first, then re-run this command.",
            file=sys.stderr,
        )
        return 2

    unit_path = UNIT_PATH.expanduser()
    unit_path.parent.mkdir(parents=True, exist_ok=True)
    unit_path.write_text(UNIT_TEMPLATE.format(binary=binary))
    print(f"wrote {unit_path}")

    if not _systemctl(["daemon-reload"]):
        return 2
    if not _systemctl(["enable", "--now", SERVICE_NAME]):
        return 2

    print()
    print(f"shhh-laude.service is enabled and running.")
    print(f"  status: systemctl --user status {SERVICE_NAME}")
    print(f"  logs:   journalctl --user -u {SERVICE_NAME} -f")
    return 0


def uninstall() -> int:
    unit_path = UNIT_PATH.expanduser()
    had_unit = unit_path.exists()

    # Best-effort stop+disable; ignore errors if service is already gone.
    _systemctl(["disable", "--now", SERVICE_NAME], check=False)

    if had_unit:
        unit_path.unlink()
        print(f"removed {unit_path}")
    else:
        print(f"no unit file at {unit_path}, nothing to remove")

    _systemctl(["daemon-reload"], check=False)

    print()
    print("shhh-laude.service is stopped and removed.")
    print("To also remove the Python package, run:")
    print()
    print("  pip uninstall shhh-laude")
    return 0


def _systemctl(args: list, check: bool = True) -> bool:
    cmd = ["systemctl", "--user", *args]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True)
    except FileNotFoundError:
        if check:
            print("shhh-laude: systemctl not found; is systemd installed?", file=sys.stderr)
        return False
    if result.returncode != 0 and check:
        print(f"shhh-laude: `{' '.join(cmd)}` failed:", file=sys.stderr)
        print(result.stderr, file=sys.stderr)
        return False
    return True


def _find_binary() -> Optional[str]:
    found = shutil.which("shhh-laude")
    if found:
        return found
    candidate = Path(sys.argv[0]).resolve()
    if candidate.name == "shhh-laude" and os.access(candidate, os.X_OK):
        return str(candidate)
    return None
