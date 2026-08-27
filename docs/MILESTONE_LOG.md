# 里程碑审查日志

> 每个里程碑完成后更新：独立审查（测试 + 证据）+ 项目更新。日期以本地时区为准。

## 2026-08-28 — L0 完成 + P1 完成 + P2 构建验证

### P1 本机 BepInEx IL2CPP 构建环境 ✅
- 安装 .NET SDK 8.0.424（winget，官方源）；编译目标 `net8.0`（BepInEx 6 IL2CPP 运行在 .NET 6+ 运行时）。
- 临时启用本地 Kit，启动 FM26 生成 `BepInEx/interop`（159 个程序集），验证后保留游戏目录待用。
- 交付：
  - `tools/generate_csproj.py`：按白名单引用 FM/SI/Unity interop 与 BepInEx core；interop 一律 `Private=false`，不进 Git。
  - `tools/build_plugin.py`：生成 → `dotnet build` → 收集 `dist/FMDialogueAILab.dll`。
  - `.github/workflows/ci.yml`：说明 interop 为本机生成物，CI 只跑 Python 单测。
- 审查结论：构建管线端到端可用（首次 7.5KB DLL），interop 不提交、无密钥。
- 遇到并修复：缺 .NET SDK、net6 无 target pack（改 net8.0）、BasePlugin 命名空间 `BepInEx.Unity.IL2CPP`、UQuery 重载二义性（改递归遍历）、Il2Cppmscorlib 引用缺失。

### P2 最小可加载插件 ✅（构建/部署验证）
- `src/plugin/Plugin.cs`：`[BepInPlugin] : BasePlugin`，`Load()` 写日志；0.1.0。
- `dist/FMDialogueAILab.dll` 已部署到游戏 `BepInEx/plugins/`，待游戏内日志确认加载行。

### P3 只读 UI 探针（编码完成，待游戏内验证）
- `src/plugin/UiProbe.cs`：枚举 UIDocument + 递归统计 TextElement；反射定位 `FM.UI.PanelManager.OnPanelLoadedInternal` 打 Postfix；全部 fail-open。
- 开关 `[General] UiProbeEnabled`（默认 true）。

### P4 本地确定性改写（sidecar 侧完成，单测通过）
- `src/sidecar/sidecar.py`：POST `/v1/scene`；确定性引擎按场景加中文语气前缀，保留 index/顺序/binding；语义守卫校验数量/索引/富文本/空文本；actions 首版恒空。
- 端到端 HTTP 验证：200 + 正确 rewrites；畸形请求 → 400 fail-open。
- `tests/test_sidecar.py`：14 项测试全过（连同既有 2 项 mod_manager 测试共 16 项）。

### 待办（下一轮）
- [ ] 游戏内验证 P2 加载行 + P3 探针输出（UDocument 枚举 / PanelManager patch）
- [ ] P5 接入真实 LLM 网关 + 故障注入回归
- [ ] P6 场景上下文提取（绑定 ContinueFlowState）
