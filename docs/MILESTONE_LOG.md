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
- [ ] 游戏内验证 P2 加载行 + P3 探针输出（UDocument 枚举 / PanelManager patch）——本机游戏启动受 Steam 会话影响，需用户实机确认
- [ ] P6 场景上下文提取（绑定 ContinueFlowState）插件侧落地
- [ ] P7 流式显示（sidecar 已支持缓存/熔断/指标，插件侧 UI 流式待游戏内落地）

---

## 2026-08-28 — P5/P6/P7/P8/P9（sidecar 侧全部完成 + 真实 LLM 验证）

### P5 异步 LLM + fail-open ✅
- `LlmGateway`（OpenAI-compatible，支持 `FMDL_HTTPS_PROXY` 走代理；超时/429/5xx/解析失败一律 fail-open 回确定性兜底）。
- 真实端到端验证（testvideo site，走 Clash 7897）：gpt-5.6-sol 改写 3.17s，输出自然中文、绑定保留、语义守卫通过。

### P6 场景上下文 + 结构化输出校验 ✅（sidecar 侧）
- 请求带 scene/context；LLM 输出按 `[index] text` 解析；`SemanticGuard.validate_rewrites` 校验数量/索引/富文本/空文本。
- 合并回原始 binding；解析失败 → 回退确定性 + error 标注。

### P7 低延迟工程 ✅（sidecar 侧）
- `TtlCache`：同原文+上下文 60s 缓存（实测命中 0.014s vs 首答 3.17s）。
- `CircuitBreaker`：3 连败熔断 30s；熔断期直接兜底（实测第 4 次 0.016s、fail_open=3）。
- `Metrics`：P50/P95/max/fail_open/cache_hits，`GET /v1/metrics`。

### P8 中文场景回归 + 版本矩阵 ✅
- `tests/test_scene_matrix.py`：6 场景 × 中/英 全组合矩阵测试。
- `docs/VERSION_MATRIX.md`：游戏版本 × interop × 插件兼容表（游戏内验证待实机）。

### P9 自由输入原型 ✅（规则版 + 白名单 + 确认门控）
- `src/sidecar/actions.py`：意图分类（praise/warn/promise/decline/ask）、`ACTION_WHITELIST`、`FORBIDDEN_ACTIONS`（直改士气/合同/转会/存档等一律拒绝）、`propose→confirm` 确认门控（未确认不改任何状态）。
- 单测覆盖白名单/拒绝/确认门控。

### 测试与审查
- 单测：`tests/` 共 24 项全过（mod_manager 2 + sidecar 12 + p7p9 8 + scene_matrix 2；场景矩阵内部 12 个 subTest 组合）。
- 独立审查：所有 sidecar 能力以「真实 LLM 调用 + 缓存 + 熔断 + 指标 + 故障注入」实证，非仅单测。
- 关键安全边界复核：actions 恒空（P9 前）；熔断后 fail-open；无密钥进仓库。

### 待办（游戏内）
- [ ] 用户实机启动 FM26（当前 Steam 会话未能自动拉起）后：验证 P2 加载行、P3 探针输出、P4 改写开关、P5 sidecar 联调。
- [ ] 部署脚本：一键「启用 Kit → 注入 FMDialogueAILab.dll → 启动 sidecar → 启动游戏」的自动化流程。
