#!/usr/bin/env python
"""实机验证部署助手：把 clean-room 插件部署进 FM26 并可逆恢复。

用法（在 fm26-ai-dialogue-lab 目录）：
  python tools/deploy_plugin.py deploy [--kit <Kit>] [--game <FM26>] [--dist dist]
  python tools/deploy_plugin.py deploy --no-sidecar   # 不启动 sidecar（仅插件）
  python tools/deploy_plugin.py restore              # 恢复：移除插件 DLL + 停用 Kit

流程：
  1) deploy：检查 FM26 未运行 → 启用本地 Kit → 复制 dist/FMDialogueAILab.dll 到
     BepInEx/plugins/ → （可选）后台启动 sidecar（确定性模式，P4 即验）。
  2) 用户启动 FM26 查看 BepInEx/LogOutput.log。
  3) restore：删除插件 DLL → 停用 Kit（游戏目录恢复纯净）。
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DEFAULT_KIT = Path(r"C:\Users\25671\FM26-AI-Dialogue-Kit")
DEFAULT_GAME = Path(r"C:\Program Files (x86)\Steam\steamapps\common\Football Manager 26")
PLUGIN_DLL = "FMDialogueAILab.dll"


def fm_running() -> bool:
    r = subprocess.run(["tasklist.exe", "/FI", "IMAGENAME eq fm.exe", "/FO", "CSV", "/NH"],
                       capture_output=True, text=True, errors="replace")
    return '"fm.exe"' in r.stdout.lower()


def run_py(args: list[str]) -> int:
    return subprocess.run([sys.executable, *args], check=False).returncode


def deploy(args: argparse.Namespace) -> int:
    if fm_running():
        raise SystemExit("FM26 正在运行。请先保存并退出游戏。")
    game: Path = args.game
    plugins = game / "BepInEx" / "plugins"
    dll = args.dist / PLUGIN_DLL
    if not dll.exists():
        raise SystemExit(f"缺少构建产物 {dll}；请先运行 python tools/build_plugin.py")

    # 1) 启用 Kit
    rc = run_py([str(args.kit / "toggle_mod.py"), "enable"])
    if rc != 0:
        raise SystemExit("启用 Kit 失败")

    # 2) 复制插件 DLL（若 plugins 目录不存在则创建）
    plugins.mkdir(parents=True, exist_ok=True)
    shutil.copy2(str(dll), str(plugins / PLUGIN_DLL))
    print(f"插件已部署：{plugins / PLUGIN_DLL}")

    # 3) 可选 sidecar
    if not args.no_sidecar:
        sidecar = REPO / "src" / "sidecar" / "sidecar.py"
        env = dict(os.environ)
        env.setdefault("FMDL_MODE", args.mode)
        log = REPO / "build" / "sidecar.log"
        log.parent.mkdir(parents=True, exist_ok=True)
        with open(log, "w", encoding="utf-8") as fh:
            subprocess.Popen([sys.executable, str(sidecar), "--mode", args.mode],
                             env=env, stdout=fh, stderr=subprocess.STDOUT,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        print(f"sidecar 已启动（mode={args.mode}，日志 {log}）。")
    print("下一步：启动 FM26，查看 BepInEx/LogOutput.log 中 'FM Dialogue AI Lab' 与 '[UiProbe]' 行。")
    return 0


def restore(args: argparse.Namespace) -> int:
    game: Path = args.game
    if fm_running():
        raise SystemExit("FM26 正在运行。请先保存并退出游戏。")
    dll = game / "BepInEx" / "plugins" / PLUGIN_DLL
    if dll.exists():
        dll.unlink()
        print("已移除插件 DLL")
    rc = run_py([str(args.kit / "toggle_mod.py"), "disable"])
    if rc != 0:
        print("警告：Kit 停用失败，请手动检查（toggle_mod.py status）")
    else:
        print("Kit 已停用，游戏目录已恢复纯净。")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("deploy")
    d.add_argument("--kit", type=Path, default=DEFAULT_KIT)
    d.add_argument("--game", type=Path, default=DEFAULT_GAME)
    d.add_argument("--dist", type=Path, default=REPO / "dist")
    d.add_argument("--no-sidecar", action="store_true")
    d.add_argument("--mode", default="deterministic", choices=("deterministic", "llm", "auto"))
    d.set_defaults(fn=deploy)
    r = sub.add_parser("restore")
    r.add_argument("--kit", type=Path, default=DEFAULT_KIT)
    r.add_argument("--game", type=Path, default=DEFAULT_GAME)
    r.set_defaults(fn=restore)
    args = ap.parse_args()
    return args.fn(args)


if __name__ == "__main__":
    raise SystemExit(main())
