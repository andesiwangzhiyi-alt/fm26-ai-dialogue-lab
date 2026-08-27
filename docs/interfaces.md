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

> 技术栈逐层一手核实（BepInEx/Il2CppInterop/Harmony 上游源码 + Unity 6000.0 官方文档）见
> `docs/research-data/subagent-reports/BepInEx_Il2CppInterop_Harmony_UITK_research.md`。

- 使用 `PanelSettings` / `UIDocument` / `VisualElement`（fm26ultrawidefix README 实测）。
- IL2CPP 下 `resolvedStyle`（接口分发属性）可能静默抛异常；`ve.layout`（Rect 结构）更可靠；对象身份用 `ve.Pointer`（而非 `GetHashCode`）。
- 场景切换会重置样式/状态 → 生态常用「持久 GameObject + 轮询」：
  ```csharp
  var go = new GameObject("Poller"); GameObject.DontDestroyOnLoad(go);
  go.AddComponent<MyPollBehaviour>();
  ```
  （FM26Access 焦点轮询 ~1.7s；fm26ultrawidefix 每 30 帧重放）
- **最底层文本 Hook 点**：`UnityEngine.UIElements.TextElement.text` setter（改值触发 `ChangeEvent<string>`）——零 FM26 私有依赖，可先于任何 FM 私有类型验证链路。
- 工具链版本与许可证（2026-08-27 核实）：BepInEx 6 IL2CPP 仅 Bleeding Edge 构建（LGPL-2.1）；Il2CppInterop v1.5.3（LGPL-3.0，Unity 6 为显式维护目标）；Harmony 2.4.2（MIT）。分发修改版时 LGPL 有提供源码/告知义务，Harmony/MIT 无此义务。
- 更新脆弱点：游戏更新触发 interop 重生成（`UpdateInteropAssemblies=true`）→ FM 私有类型面可能漂移；`NativeMethodInfoPtr_*` ABI 依赖生成器形态；Harmony 文档警告方法被内联时补丁不生效（fallback：打 `TextElement.text` 等非内联公共 setter）。

## 4. 可 Hook 的界面事件（公开源码证据）

> 完整逐仓库核对（提交 SHA / 源码行号 / License 文件）见
> `docs/research-data/subagent-reports/FM26-PC-open-source-interface-research-zh-CN.md`。

**场景识别首选（按 clean-room 价值排序，而非每帧遍历 UI）：**

| 类型 / 成员 | 说明 | 来源 |
|---|---|---|
| `FM.UI.PanelManager.OnPanelLoadedInternal(SI.Bindable.Panel, PanelLayer)` + `PanelClosed` | Panel 进出；可取 `PanelID.name/ID/Title.TranslatedString`、层级、`panel.Pointer` | DnDeezNuts v0.2.7 source（GPL-3.0，只读） |
| `FM.UI.PanelHistoryManager.OnBackEvent` / `OnHistoryIndexChanged` | 页面历史与返回 | 同上 |
| `FM.UI.ContinueManagerModule.SetContinueState(ContinueFlowState)` | 模拟/继续流程；枚举含 `PressConference`、`TeamTalk`、`FullTimeTeamTalk`、`TunnelInterview` | 同上 |
| `SI.Bindable.NotificationManager.TriggerNewEvent(title, description)` | 通知标题与正文 | 同上 |
| `FM.UI.FMDialogHandler.HandleTriggerDialogEvent` / `HandleDialogTriggerFromPlugin` | 对话框触发 | FM26Access DialogHandlerPatches（MIT） |
| `SI.Bindable.DialogManager.CloseCurrentDialogEvent` | 对话框关闭 | 同上 |
| `FMNavigationManager.CurrentFocus` | 焦点变化时更新 | oasis1701 README（无 LICENSE，仅观察） |
| `SI.UI.NavigatableVisualElement.OnFocusEvent` | 可 Harmony Postfix 截获 | FM26Access FocusTrackingPatches（MIT） |
| `FM.Match.MatchCommentaryComponent.m_commentaryState.message` | `ValueWithChangeNotify<string>`，反射定位；`CommentaryState.isVisible` | FM26Access MatchCommentaryAnnouncer（MIT） |
| `FM.Match.Match.m_commentaryEvents` / `SI.MatchTypes.CommentaryEventDefinitions` | 比赛事件列表 | DnDeezNuts v0.2.7 source（GPL-3.0，只读） |
| `UnityEngine.Object.FindObjectsOfType<UIDocument>()` + `rootVisualElement` | 枚举 UI 文档 | FM26Access UIContextDetector（MIT） |
| `UnityEngine.UIElements.TextElement.text` | **最底层最稳 Hook 点**：setter 触发 `ChangeEvent<string>` | Unity 6000.0 官方文档 |
| `UnityEngine.UIElements.TextField` | 文本输入；`value` 只改视图不改数据模型 | FM26Access TextEntryController 注释（MIT） |
| `UnityEngine.UIElements.Clickable.Invoke` | 点击回调（FM26Access 标为 DEBUG，不建议生产主 Hook） | FM26Access Plugin.cs（MIT） |

**取数双路径（重要）：**
- **UI 树**：`UIDocument.rootVisualElement` 递归找 `TextElement`/`Label`/`Button`；
- **binding store**：Team Talk 选项在 `BindingRoot_TeamTalkPanel` 对应 `SI.Bindable` binding store（键 `ActionTitle`），**不在** VisualElement 文本节点（FM26Access TeamTalkAnnouncer，MIT）。
- clean-room 建议：先定位当前最高优先级 ModalDialog/Card/Overlay Panel，再在树/binding store 内取文本，避免把被遮挡的底层页面一起送给模型。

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
