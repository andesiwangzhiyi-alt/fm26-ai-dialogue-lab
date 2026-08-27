# FM26 版本兼容矩阵

> 每轮验证后更新。规则：游戏更新会触发 interop 重生成（`UpdateInteropAssemblies=true`），FM 私有类型面可能漂移，Hook 需重测。
> 判定字段：加载 ✅ = Chainloader 能加载；探针 ✅ = P3 只读探针输出正常；改写 ✅ = P4+ 改写可用且回退正常。

| 日期 | 游戏版本 | BepInEx | interop 重生成 | 本插件 DLL | 加载 | 探针 | 改写 | 备注 |
|---|---|---|---|---|---|---|---|---|
| 2026-08-27 | FM26 v26.3.2 | be.755（Kit） | 首次生成（159 DLL） | v0.3.0（build 成功） | 待游戏内验证 | 待游戏内验证 | sidecar 单测+真实 LLM 已过 | 本机游戏启动受 Steam 会话影响，加载验证待用户实机确认 |
| 2026-08-28 | — | — | — | v0.3.0 | — | — | — | 见 MILESTONE_LOG |

## 已记录的可观察接口（本机 interop 产物）
- `FM.UI`、`SI.UI`、`SI.Bindable`、`FM.Match`、`SI.MatchTypes` 等 proxy 程序集存在于 `BepInEx/interop`。
- 候选 Hook（来自公开源码 + 运行时探测计划）：
  - `FM.UI.PanelManager.OnPanelLoadedInternal`（P3 探针已打 Postfix，待实机确认）
  - `FM.UI.ContinueManagerModule.SetContinueState` / `ContinueFlowState`
  - `FM.UI.FMDialogHandler.HandleTriggerDialogEvent`
  - `SI.UI.NavigatableVisualElement.OnFocusEvent`
- 待验证：`SIText.SetFinalText`、`FMNavigationManager.CurrentFocus`（无公开命中，须运行时确认）。
