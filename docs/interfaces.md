# FM26 对话模组接口事实（clean-room 观察记录）

> 本文件只记录**可从公开源码/官方文档核验的接口事实**，作为自研插件的行为规范与搜索关键字。
> 绝不把闭源 AIDialogue 的反编译实现复制进来。凡来自反编译或黑盒推断的内容都明确标注「行为推断」。

## 1. 平台与加载链

- 引擎：Unity 6000.0.52f1 + IL2CPP（x64）。游戏编译为原生代码，需 BepInEx 6 IL2CPP + Il2CppInterop 生成的 interop 程序集访问游戏类型。
- 启动链：`fm.exe` → `winhttp.dll`/Doorstop → BepInEx 6 → 加载 `BepInEx/plugins/*.dll`（本机已实测）。
- 分发：Thunderstore `BepInEx/BepInExPack_FootballManager26` 为社区指定 IL2CPP 包；构建需游戏先运行一次生成 interop。

## 2. 插件骨架（BepInEx 6 IL2CPP，公开文档）

```csharp
[BepInPlugin("com.example.mymod", "My Mod", "0.1.0")]
public class Plugin : BasePlugin
{
    public override void Load() { Log.LogInfo("loaded"); }
    public override bool Unload() { return base.Unload(); }
}
```

- 依据：BepInEx 官方文档「创建插件工程」「IL2CPP 安装」；FM26Access `Plugin.cs`（MIT）。

## 3. UI 体系（FM26 是 UI Toolkit，不是 uGUI）

- 使用 `PanelSettings` / `UIDocument` / `VisualElement`（fm26ultrawidefix README 实测）。
- IL2CPP 下 `resolvedStyle`（接口分发属性）可能静默抛异常；`ve.layout`（Rect 结构）更可靠。
- 场景切换会重置样式/状态 → 生态常用「持久 GameObject + 轮询」：
  ```csharp
  var go = new GameObject("Poller"); GameObject.DontDestroyOnLoad(go);
  go.AddComponent<MyPollBehaviour>();
  ```
  （FM26Access 焦点轮询 ~1.7s；fm26ultrawidefix 每 30 帧重放）

## 4. 可 Hook 的界面事件（公开源码证据）

| 类型 / 成员 | 说明 | 来源 |
|---|---|---|
| `FMNavigationManager.CurrentFocus` | 焦点变化时更新 | oasis1701 README（无 LICENSE，仅观察） |
| `NavigatableVisualElement.OnFocusEvent` | 可用 Harmony Postfix 截获 | FM26Access FocusTrackingPatches（MIT） |
| `FMDialogHandler.HandleTriggerDialogEvent` / `HandleDialogTriggerFromPlugin` | 对话框触发 | FM26Access DialogHandlerPatches（MIT） |
| `DialogManager.CloseCurrentDialogEvent` | 对话框关闭 | FM26Access DialogHandlerPatches（MIT） |
| `UnityEngine.Object.FindObjectsOfType<UIDocument>()` + `rootVisualElement` | 枚举 UI 文档 | FM26Access UIContextDetector（MIT） |
| 容器类型：`CascadingMenuPopup`、`CascadingMenu`、`ListPopup`、`FloatingElement`、`unity-base-popup-container` | 识别弹层/列表 | FM26Access UIContextDetector（MIT） |
| `UnityEngine.UIElements.TextField` | 文本输入控件；`value` 只改视图不改数据模型 | FM26Access TextEntryController 注释（MIT） |
| `UnityEngine.UIElements.Clickable.Invoke` | 点击回调（可 Hook 观察点击元素） | FM26Access Plugin.cs（MIT） |

## 5. AIDialogue 行为面（黑盒/兼容性推断，非源码事实）

- 支持的对话场景（下载页原文）：一对一球员/经纪人对话（弹窗）、球员+经纪人小组会（全屏）、队会、新闻发布会、隧道采访、更衣室训话。
- 已知 UI 场景名（来自此前兼容性分析）：`SpeakToCard`、`TeamSpeakToCard`、`PressConferenceCard`、`PlayerAgentMeetingCard`、`PressConferenceSingleQuestionCard`、`TeamTalkPanel`、`TunnelInterviewPanel`。
- 参考 Hook 点：`SIText.SetFinalText`（此前兼容性分析确认；**签名/完整类型名尚未用自研插件验证**）。
- 请求流程（行为推断）：识别场景 → 收集原文与可读上下文 → 组 prompt → 调 Chat Completions → 写回 UI（先显示 thinking 占位）→ 玩家点原按钮 → FM 原生逻辑执行。
- 失败行为（下载页 FAQ 推断）：`[Rate limited]` 显示并暂停改写；`AI error`/401 对应密钥/网络问题；设计上应 fail-open 回原文（需自研显式实现）。

## 6. 待验证项（P3 只读探针目标）

- [ ] `SIText.SetFinalText` 类型完整名、方法签名、参数含义
- [ ] 各场景面板在 UI Toolkit 树中的挂载点与生命周期（进入/退出/销毁）
- [ ] 选项按钮与文本元素的绑定关系（改写文本后点击是否仍走原效果）
- [ ] FM26 小版本更新后上述接口是否漂移
