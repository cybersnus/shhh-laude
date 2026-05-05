from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

UNIT_TEMPLATE = """[Unit]
Description=Voicelock — mute other mics while Claude Code's voice is recording
After=default.target

[Service]
Type=simple
ExecStart={binary} daemon
Restart=on-failure
RestartSec=3

[Install]
WantedBy=default.target
"""

UNIT_PATH = Path("~/.config/systemd/user/voicelock.service")


def install() -> int:
    binary = _find_binary()
    if binary is None:
        print(
            "voicelock: cannot find the voicelock binary on PATH.\n"
            "Install with `pip install --user .` first, then re-run this command.",
            file=sys.stderr,
        )
        return 2

    unit_path = UNIT_PATH.expanduser()
    unit_path.parent.mkdir(parents=True, exist_ok=True)
    unit_path.write_text(UNIT_TEMPLATE.format(binary=binary))

    print(f"wrote {unit_path}")
    print()
    print("To enable and start it, run:")
    print()
    print("  systemctl --user daemon-reload")
    print("  systemctl --user enable --now voicelock.service")
    print()
    print("Then check it with:")
    print()
    print("  systemctl --user status voicelock.service")
    print("  journalctl --user -u voicelock.service -f")
    return 0


def _find_binary() -> str | None:
    found = shutil.which("voicelock")
    if found:
        return found
    candidate = Path(sys.argv[0]).resolve()
    if candidate.name == "voicelock" and os.access(candidate, os.X_OK):
        return str(candidate)
    return None
