from __future__ import annotations

import argparse
import logging
import sys
from typing import Optional

from . import __version__

EXIT_OK = 0
EXIT_USAGE = 1
EXIT_BACKEND = 2


def main(argv: Optional[list[str]] = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return EXIT_USAGE

    _configure_logging(args.verbose)

    if args.command == "daemon":
        return _run_daemon()
    if args.command == "install-systemd":
        from .install_systemd import install
        return install()
    if args.command == "uninstall-systemd":
        from .install_systemd import uninstall
        return uninstall()

    print(f"shhh-laude: unknown command: {args.command}", file=sys.stderr)
    return EXIT_USAGE


def _run_daemon() -> int:
    from .daemon import Daemon
    from .pulse_backend import PulseBackend

    try:
        backend = PulseBackend()
    except Exception as exc:
        print(f"shhh-laude: cannot connect to pulseaudio: {exc}", file=sys.stderr)
        return EXIT_BACKEND

    daemon = Daemon(backend)
    daemon.install_signal_handlers()
    try:
        daemon.run()
    finally:
        backend.close()
    return EXIT_OK


def _configure_logging(verbose: bool) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        stream=sys.stderr,
    )


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="shhh-laude",
        description=(
            "Watch for Claude Code's mic stream and auto-mute every other "
            "application that holds the microphone open. Restores when "
            "Claude's stream closes."
        ),
    )
    parser.add_argument("--version", action="version", version=f"shhh-laude {__version__}")
    parser.add_argument("-v", "--verbose", action="store_true", help="debug logging")

    sub = parser.add_subparsers(dest="command")
    sub.add_parser("daemon", help="run the watcher in the foreground")
    sub.add_parser(
        "install-systemd",
        help="write and enable a systemd user unit that runs the daemon on login",
    )
    sub.add_parser(
        "uninstall-systemd",
        help="stop, disable, and remove the systemd user unit",
    )
    return parser


if __name__ == "__main__":
    sys.exit(main())
