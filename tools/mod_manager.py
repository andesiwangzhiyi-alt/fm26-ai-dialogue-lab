#!/usr/bin/env python
"""Safely move a complete BepInEx payload in or out of FM26."""
from __future__ import annotations

import argparse
import shutil
import subprocess
from pathlib import Path

PATHS = ("BepInEx", "dotnet", "changelog.txt", "doorstop_config.ini", "winhttp.dll", ".doorstop_version")


def fm_running() -> bool:
    result = subprocess.run(
        ["tasklist.exe", "/FI", "IMAGENAME eq fm.exe", "/FO", "CSV", "/NH"],
        capture_output=True,
        text=True,
        errors="replace",
        check=False,
    )
    return '"fm.exe"' in result.stdout.lower()


def state(payload: Path, game: Path) -> str:
    in_game = [name for name in PATHS if (game / name).exists()]
    in_payload = [name for name in PATHS if (payload / name).exists()]
    if len(in_game) == len(PATHS) and not in_payload:
        return "enabled"
    if len(in_payload) == len(PATHS) and not in_game:
        return "disabled"
    return "mixed"


def move_all(source: Path, target: Path) -> None:
    target.mkdir(parents=True, exist_ok=True)
    missing = [name for name in PATHS if not (source / name).exists()]
    conflicts = [name for name in PATHS if (target / name).exists()]
    if missing or conflicts:
        raise RuntimeError(f"refusing move: missing={missing}, conflicts={conflicts}")
    moved: list[str] = []
    try:
        for name in PATHS:
            shutil.move(str(source / name), str(target / name))
            moved.append(name)
    except Exception:
        for name in reversed(moved):
            if (target / name).exists() and not (source / name).exists():
                shutil.move(str(target / name), str(source / name))
        raise


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("status", "enable", "disable"))
    parser.add_argument("--kit", type=Path, required=True)
    parser.add_argument("--game", type=Path, required=True)
    args = parser.parse_args()
    payload = args.kit / "payload"
    current = state(payload, args.game)
    if args.action == "status":
        print(current)
        return 0 if current != "mixed" else 1
    if fm_running():
        raise SystemExit("FM26 is running; save and exit before moving mod files.")
    if args.action == "enable" and current == "disabled":
        move_all(payload, args.game)
        print("enabled")
        return 0
    if args.action == "disable" and current == "enabled":
        move_all(args.game, payload)
        print("disabled")
        return 0
    if current == args.action.removesuffix("e") + "ed":
        print(current)
        return 0
    raise SystemExit(f"refusing operation from state: {current}")


if __name__ == "__main__":
    raise SystemExit(main())
