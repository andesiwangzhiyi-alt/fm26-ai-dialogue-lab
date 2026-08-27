#!/usr/bin/env python
"""P1/P2 build driver: generate csproj against local interop, then dotnet build.

Usage:
  python tools/build_plugin.py [--game <FM26 dir>] [--out build/plugin] [--dist dist]
Output DLL: <dist>/FMDialogueAILab.dll (interop refs are Private=false -> not copied).
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DEFAULT_GAME = Path(r"C:\Program Files (x86)\Steam\steamapps\common\Football Manager 26")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--game", type=Path, default=DEFAULT_GAME)
    ap.add_argument("--out", type=Path, default=REPO / "build" / "plugin")
    ap.add_argument("--dist", type=Path, default=REPO / "dist")
    ap.add_argument("--src", type=Path, default=REPO / "src" / "plugin")
    args = ap.parse_args()

    # 1) generate csproj
    gen = subprocess.run(
        [sys.executable, str(REPO / "tools" / "generate_csproj.py"), "--game", str(args.game), "--out", str(args.out)],
        text=True, capture_output=True,
    )
    print(gen.stdout, end="")
    if gen.returncode != 0:
        print(gen.stderr, file=sys.stderr)
        return gen.returncode

    # 2) copy source files (if not already inside build dir)
    args.out.mkdir(parents=True, exist_ok=True)
    for f in list(args.src.glob("*.cs")) + list((REPO / "src" / "shared").glob("*.cs")):
        (args.out / f.name).write_text(f.read_text(encoding="utf-8"), encoding="utf-8")

    # 3) dotnet build
    env_cmd = ["dotnet", "build", str(args.out / "FMDialogueAILab.csproj"), "-c", "Release", "-v", "m", "--nologo"]
    b = subprocess.run(env_cmd, text=True, capture_output=True)
    print(b.stdout[-4000:], end="")
    if b.returncode != 0:
        print(b.stderr[-2000:], file=sys.stderr)
        return b.returncode

    # 4) collect output
    args.dist.mkdir(parents=True, exist_ok=True)
    candidates = [
        args.out / "bin" / "Release" / "net8.0" / "FMDialogueAILab.dll",
        args.out / "bin" / "Release" / "FMDialogueAILab.dll",
        args.out / "Release" / "FMDialogueAILab.dll",
        args.out / "FMDialogueAILab.dll",
    ]
    src_dll = next((p for p in candidates if p.exists()), None)
    if src_dll is None:
        print("未找到构建输出 DLL；实际输出位置：", file=sys.stderr)
        for c in candidates:
            print("  ", c, "->", c.exists(), file=sys.stderr)
        return 1
    (args.dist / "FMDialogueAILab.dll").write_bytes(src_dll.read_bytes())
    print(f"构建成功：{args.dist / 'FMDialogueAILab.dll'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
