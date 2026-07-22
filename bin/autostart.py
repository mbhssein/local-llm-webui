#!/usr/bin/env python3
"""Install or remove the per-user macOS login launcher."""

from __future__ import annotations

import os
import plistlib
import subprocess
import sys
from pathlib import Path

LABEL = "local.local-llm-webui.autostart"


def domain() -> str:
    return f"gui/{os.getuid()}"


def plist_path() -> Path:
    return Path.home() / "Library" / "LaunchAgents" / f"{LABEL}.plist"


def run(*args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, check=check, text=True)


def uninstall(remove_file: bool = True) -> None:
    run("launchctl", "bootout", domain(), str(plist_path()), check=False)
    if remove_file:
        plist_path().unlink(missing_ok=True)


def install() -> None:
    root = Path(__file__).resolve().parent.parent
    command = root / "Auto Start Local LLM WebUI.command"
    if not command.is_file():
        raise SystemExit(f"Missing startup command: {command}")

    payload = {
        "Label": LABEL,
        "LimitLoadToSessionType": "Aqua",
        "ProcessType": "Background",
        "ProgramArguments": ["/usr/bin/open", "-g", str(command)],
        "RunAtLoad": True,
        "StandardErrorPath": "/tmp/local-llm-webui-autostart.log",
        "StandardOutPath": "/tmp/local-llm-webui-autostart.log",
    }
    target = plist_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(".plist.tmp")
    with temporary.open("wb") as stream:
        plistlib.dump(payload, stream, sort_keys=False)
    temporary.replace(target)
    os.chmod(target, 0o600)

    run("launchctl", "bootout", domain(), str(target), check=False)
    run("launchctl", "bootstrap", domain(), str(target))
    run("launchctl", "enable", f"{domain()}/{LABEL}")
    print(f"Installed login startup: {target}")


def status() -> None:
    result = run("launchctl", "print", f"{domain()}/{LABEL}", check=False)
    raise SystemExit(result.returncode)


def main() -> None:
    action = sys.argv[1] if len(sys.argv) == 2 else "status"
    if action == "install":
        install()
    elif action == "uninstall":
        uninstall()
        print("Removed login startup")
    elif action == "status":
        status()
    else:
        raise SystemExit("usage: ./bin/autostart.py [install|uninstall|status]")


if __name__ == "__main__":
    main()
