#!/usr/bin/env python
"""P1: generate a .csproj that references the local FM26 BepInEx interop assemblies.

Keeps the game's machine-generated interop DLLs OUT of git (they are derived
from the game and are not distributable). The generated project lives under
build/ and is gitignored.
"""
from __future__ import annotations

import argparse
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DEFAULT_GAME = Path(r"C:\Program Files (x86)\Steam\steamapps\common\Football Manager 26")
CORE_REFS = ("BepInEx.Core.dll", "BepInEx.Unity.IL2CPP.dll", "Il2CppInterop.Runtime.dll", "0Harmony.dll")
INTEROP_SKIP = {"__Generated.dll"}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--game", type=Path, default=DEFAULT_GAME)
    ap.add_argument("--out", type=Path, default=REPO / "build" / "plugin")
    args = ap.parse_args()

    game: Path = args.game
    interop = game / "BepInEx" / "interop"
    core = game / "BepInEx" / "core"
    if not interop.is_dir():
        raise SystemExit(
            f"未找到 interop 目录：{interop}\n"
            "请先在游戏目录启用 BepInEx 并启动一次 FM26（生成 interop 后停用），再运行本脚本。"
        )

    out = args.out
    out.mkdir(parents=True, exist_ok=True)

    refs = []
    for name in CORE_REFS:
        dll = core / name
        if not dll.exists():
            raise SystemExit(f"缺少 BepInEx core 引用：{dll}")
        refs.append(f'    <Reference Include="{Path(name).stem}"><HintPath>{core / name}</HintPath><Private>false</Private></Reference>')
    # 只引用真正需要的 FM/SI 互操作程序集（不引入 Il2Cppmscorlib 等 facade，
    # 避免与 net6.0 基类库冲突）。
    INTEROP_WHITELIST = {
        "FM.UI.dll", "FM.Match.dll", "FM.GamePlugin.dll", "FM.GameConfig.dll", "FMGame.dll",
        "SI.UI.dll", "SI.Bindable.dll", "SI.Core.dll", "SI.Services.dll", "SI.MatchTypes.dll",
        "Assembly-CSharp.dll", "UnityEngine.CoreModule.dll", "UnityEngine.UIElementsModule.dll",
        "UnityEngine.UIModule.dll", "UnityEngine.IMGUIModule.dll", "UnityEngine.TextRenderingModule.dll",
        "Il2Cppmscorlib.dll",  # UnityEngine.Object 等经 Il2Cpp facade 引用 System.Object
    }
    interop_dlls = [d for d in interop.glob("*.dll") if d.name in INTEROP_WHITELIST]
    missing = INTEROP_WHITELIST - {d.name for d in interop_dlls}
    if missing:
        print(f"（提示）interop 中未找到白名单程序集：{sorted(missing)}")
    for dll in sorted(interop_dlls):
        refs.append(f'    <Reference Include="{dll.stem}"><HintPath>{interop / dll.name}</HintPath><Private>false</Private></Reference>')

    csproj = f"""<Project Sdk="Microsoft.NET.Sdk">

  <PropertyGroup>
    <TargetFramework>net8.0</TargetFramework>
    <LangVersion>latest</LangVersion>
    <Nullable>disable</Nullable>
    <ImplicitUsings>disable</ImplicitUsings>
    <AssemblyName>FMDialogueAILab</AssemblyName>
    <RootNamespace>FMDialogueAILab</RootNamespace>
    <GenerateAssemblyInfo>true</GenerateAssemblyInfo>
    <AppendTargetFrameworkToOutputPath>false</AppendTargetFrameworkToOutputPath>
    <CopyLocalLockFileAssemblies>false</CopyLocalLockFileAssemblies>
    <GenerateDocumentationFile>false</GenerateDocumentationFile>
    <NoWarn>$(NoWarn);CS8618;CS8767</NoWarn>
  </PropertyGroup>

  <ItemGroup>
{chr(10).join(refs)}
  </ItemGroup>

</Project>
"""
    (out / "FMDialogueAILab.csproj").write_text(csproj, encoding="utf-8")
    print(f"已生成 {out / 'FMDialogueAILab.csproj'}（{len(refs)} 个引用）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
