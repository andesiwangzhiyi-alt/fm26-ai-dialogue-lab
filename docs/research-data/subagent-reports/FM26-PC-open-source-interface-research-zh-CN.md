# FM26 / FM 系列 PC 开源模组、BepInEx 插件与可复用接口调研

> 核对时间：2026-08-27（UTC+8）。范围仅限公开仓库、公开 Release/Thunderstore 页面和其源码；不把 README 自称“open source”等同于已授予许可证，也不把代码注释中的“verified live”提升为本报告亲自进游戏复测。

## 一、结论先行

1. **FM26 PC 已形成一个小但真实的 BepInEx 6 + Unity IL2CPP 生态。**公开源码一致采用 `BepInEx.Unity.IL2CPP.BasePlugin`、BepInEx 生成的 `BepInEx/interop/*.dll`、`Il2CppInterop`，游戏 UI 则明显是 **Unity UI Toolkit**，不是传统 uGUI：`UIDocument`、`PanelSettings`、`VisualElement`、`TextElement` 与 SI 自定义控件共同构成界面。
2. **对 clean-room AI 对话最有价值的公开接口证据**不是摄像机或球探工具，而是两个无障碍项目：
   - `GreenBeanGravy/FM26Access`（MIT，但 2026-08-24 已归档）提供对话框、焦点、比赛解说、Team Talk binding store 等直接证据；
   - `DnDeezNuts/Football-Manager-2026-Access`（GPL-3.0，2026-08-26 发布 v0.2.7）提供更新、更完整的 Panel 生命周期、ContinueFlowState、通知、上下文菜单和 companion WebView2/localhost HTML 架构。
3. **许可证必须分层处理。**MIT 项目可作为可复用实现参考；GPL-3.0 项目若复制代码会把衍生发布带入 GPL 义务；没有 LICENSE 的项目即便源码公开也应按“不可复制”处理。对 clean-room 项目，GPL/无许可证仓库宜只用于确认“某类名/方法存在”的研究线索，再用本机合法生成的 interop 程序集独立验证和实现。
4. **没有发现 SI 官方 mod API。**下文所谓“接口”均是 BepInEx/Il2CppInterop 暴露的游戏内部类型或 Unity 公共 API，随 FM26 更新可能漂移；公开仓库也几乎都只写“FM26”，没有可靠钉死具体 `26.x.y` 游戏补丁号。因此每次游戏更新都应重新生成 interop，并以运行时探测/失败降级验证 Hook。

## 二、已核实仓库与法律可复用性

| 项目 | 真实 URL | 许可证（以仓库文件为准） | 最近可核对活动 | FM26 载体 / 判断 |
|---|---|---|---|---|
| GreenBeanGravy/FM26Access | https://github.com/GreenBeanGravy/FM26Access | MIT；第三方 Tolk/NVDA/SAAPI 另行授权（[LICENSE](https://github.com/GreenBeanGravy/FM26Access/blob/feed219d69dcac2243e6678618e696161c06bc56/LICENSE)） | HEAD `feed219d`，2026-06-21；v1.1.0 同日发布；GitHub 页面明确显示 **2026-08-24 archived**（[Releases](https://github.com/GreenBeanGravy/FM26Access/releases)） | BepInEx 6 IL2CPP，无障碍。**最直接的 MIT 参考**，但已停止活动。 |
| DnDeezNuts/Football-Manager-2026-Access | https://github.com/DnDeezNuts/Football-Manager-2026-Access | GPL-3.0（[LICENSE](https://github.com/DnDeezNuts/Football-Manager-2026-Access/blob/a0439023bd1f66ca5fd8849e33f72ab93ede9c84/LICENSE)） | 最新 Release v0.2.7，2026-08-26；发布页附构建对应 source zip（[v0.2.7](https://github.com/DnDeezNuts/Football-Manager-2026-Access/releases/tag/v0.2.7)） | BepInEx 6 IL2CPP + net8 WebView2 companion。**技术最完整、最新，但不能直接并入非 GPL clean-room 实现。** |
| oasis1701/footballmanager-accessibility | https://github.com/oasis1701/footballmanager-accessibility | **仓库根目录未发现 LICENSE** | HEAD `3c285e8`，2025-12-13，无 tag | BepInEx 6 IL2CPP、NVDA/Tolk。公开源码可核对接口，但法律上不要复制。 |
| LionelFW/fm26ultrawidefix | https://github.com/LionelFW/fm26ultrawidefix | MIT（[LICENSE.md](https://github.com/LionelFW/fm26ultrawidefix/blob/5dd60a2981210ff519dbdca05cd27facf966769c/LICENSE.md)） | HEAD / v0.2.1 `5dd60a2`，2026-04-26（[Releases](https://github.com/LionelFW/fm26ultrawidefix/releases)） | BepInEx 6 #738+；最清晰的 UI Toolkit/IL2CPP 布局实践。 |
| torojoh/FM26-Camera-Mod | https://github.com/torojoh/FM26-Camera-Mod | MIT（[LICENSE](https://github.com/torojoh/FM26-Camera-Mod/blob/d629354726ae12abcac4e70f00e4f66dcf1b3e5e/LICENSE)） | HEAD `d629354`，2025-11-02；无 tag | BepInEx 6 IL2CPP，MatchPlayback 摄像机/场景层参考。 |
| jo13310/Arthur-s---PoV-Camera-Mod | https://github.com/jo13310/Arthur-s---PoV-Camera-Mod | GPL-3.0（[LICENSE](https://github.com/jo13310/Arthur-s---PoV-Camera-Mod/blob/5dfaf80291e60c3ba2afedfcc61ad36cd4eb6d5d/LICENSE)） | HEAD `5dfaf80`，2025-11-03 | 与摄像机模组高度相关的 GPL 版本；不优先于 MIT 的 torojoh 版本。 |
| huwie3d/SceneLoader | https://github.com/huwie3d/SceneLoader | **未发现 LICENSE**；README 的 “Feel free to use” 不是标准许可证 | HEAD `b502128`，2025-11-03 | AssetBundle 场景加载 POC；技术可核对，代码不可假定可复用。 |
| jo13310/sceneloader | https://github.com/jo13310/sceneloader | **未发现 LICENSE** | HEAD `c89bbf1`，2025-11-02 | 同类 SceneLoader 变体；同样不可假定可复制。 |
| mavarobli/FMSuperScout | https://github.com/mavarobli/FMSuperScout | **仓库根目录未发现项目 LICENSE**；只有 installer 内 BepInEx 第三方许可证 | HEAD `32605d8`，2026-08-26；最新公开 Release v1.5.0 发布于 2026-08-04（[Releases](https://github.com/mavarobli/FMSuperScout/releases)） | BepInEx 进程内只读内存扫描 + 本地 Web app；活跃，但不适合作为对话 UI Hook 基础。 |
| jal-co/FMMLoader-26 | https://github.com/jal-co/FMMLoader-26 | README 声明 CC BY-NC-SA 4.0，根 LICENSE 为同一许可（[README](https://github.com/jal-co/FMMLoader-26/blob/1a6d57ee27990794633964717485525d359091eb/README.md#L48-L53)） | HEAD `1a6d57e`，2026-07-04 | Tauri/React 文件型 mod manager；支持 graphics/editor data/skins/tactics，不是 BepInEx Hook API。`NC` 使其不宜称为 OSI 意义的开源依赖。 |
| nyongrand/fmm-editor | https://github.com/nyongrand/fmm-editor | MIT（[LICENSE](https://github.com/nyongrand/fmm-editor/blob/fb37616343448f44e1988e14f33acd024e30bf04/LICENSE)） | HEAD `fb37616` / v2.26.3，2025-12-28 | README 明确是 **Football Manager Mobile 2026 `.dat`**，不是 FM26 PC；只能借鉴解析器工程结构，不能当 PC 游戏接口。 |

### Thunderstore 基座

- FM26 社区页存在官方命名空间的 [`BepInExPack_FootballManager26`](https://thunderstore.io/c/football-manager-26/p/BepInEx/BepInExPack_FootballManager26/)，当前页面数据为 **6.0.738**，创建于 2025-11-17，说明它来自 `BepInEx-Unity.IL2CPP-win-x64-6.0.0-be.738+af0cba7.zip`。
- 这是一个**修改过的** IL2CPP x64 包：页面明确说从 `Il2CppInterop.Runtime.dll` 的 `Setup()` 中移除了 `GenericMethodGetMethodHook.ApplyHook()` 以修复崩溃；不是未经修改的上游二进制。clean-room 项目应记录其来源与哈希，不要只写“BepInEx 6”。
- 页面也明确提供的能力是加载插件、运行时 patch、配置/日志、依赖管理；这能证明 FM26 已有可工作的 BepInEx 分发基座，但不能证明任何具体 FM 内部 Hook 在当前游戏补丁仍有效。

## 三、可核对的 Hook 点（按 clean-room AI 对话价值排序）

### A. Panel/对话/流程生命周期

**DnDeezNuts v0.2.7 source asset（GPL-3.0）**列出以下 Harmony 目标；源码资产：
https://github.com/DnDeezNuts/Football-Manager-2026-Access/releases/download/v0.2.7/FM26Access-v0.2.7-source.zip

- `FM.UI.PanelManager.OnPanelLoadedInternal(SI.Bindable.Panel, PanelLayer)`：新 Panel 进入时拿到 `PanelID.name`、`PanelID.ID`、`PanelID.Title.TranslatedString`、层级和 `panel.Pointer`。源码路径：`FM26Access.Plugin/Patches/PanelManagerPatches.cs` 第 11–34 行。
- `FM.UI.PanelManager.PanelClosed`：Panel 关闭。
- `FM.UI.PanelHistoryManager.OnBackEvent`、`OnHistoryIndexChanged`：页面历史与返回。
- `FM.UI.ContinueManagerModule.SetContinueState(ContinueFlowState)`：模拟/继续流程。枚举被实际使用的状态包括 `Processing`，同包的 `ArrivalReport.cs` 还列出 `PressConference`、`TeamTalk`、`FullTimeTeamTalk`、`TunnelInterview`、`Tactics`、`TeamNews`。这对识别发布会/训话/通道采访场景很有价值。
- `SI.Bindable.NotificationManager.TriggerNewEvent(string title, string description)`：可取通知标题和正文。
- 上下文菜单：`SI.UI.CascadingMenu.SetCurrentFolder`、`SI.UI.CascadingMenuPopup.ShowInternal`、`FM.Game.PluginContextMenuContributor.OnItemsReceived`、`SI.UI.ContextMenuDescriptionManipulator.RegisterCallbacksOnTarget/UnregisterCallbacksFromTarget`。

**GreenBeanGravy v1.1.0（MIT）**给出更直接的对话框 Hook：

- `FM.UI.FMDialogHandler.HandleTriggerDialogEvent` 与 `HandleDialogTriggerFromPlugin`，Postfix 接受 `FMDialogHandler __instance` 并尝试取 title/message/buttons（[源码](https://github.com/GreenBeanGravy/FM26Access/blob/feed219d69dcac2243e6678618e696161c06bc56/FootballManagerAccess/Patches/DialogHandlerPatch.cs#L34-L103)）。
- `SI.Bindable.DialogManager.CloseCurrentDialogEvent` 用于关闭检测（同文件第 80–100 行）。
- `SI.UI.NavigatableVisualElement.OnFocusEvent` 用于所有焦点变化（[源码](https://github.com/GreenBeanGravy/FM26Access/blob/feed219d69dcac2243e6678618e696161c06bc56/FootballManagerAccess/Patches/FocusTrackingPatches.cs#L18-L56)）。
- `UnityEngine.UIElements.Clickable.Invoke` 也被动态 patch 作为点击诊断，但该项目默认把它标成 DEBUG；不建议把全局 `Clickable.Invoke` 当生产主 Hook（[Plugin.cs](https://github.com/GreenBeanGravy/FM26Access/blob/feed219d69dcac2243e6678618e696161c06bc56/FootballManagerAccess/Plugin.cs#L71-L110)）。

**clean-room 含义：**场景识别优先订阅 Panel/Continue/Dialog 生命周期；不要把“每帧遍历所有 UIDocument”作为唯一入口。取候选对话文本时，应先定位当前最高优先级的 ModalDialog/Card/Overlay Panel，再在其 UI Toolkit 树或 binding store 内读取，避免把被遮挡的底层页面一起送给模型。

### B. Team Talk 与比赛解说数据

GreenBeanGravy 的 MIT 源码提供两个高度相关的具体入口：

- `FM.Match.MatchCommentaryComponent.m_commentaryState.message`：注释称它是 `ValueWithChangeNotify<string>`，同时读取 `CommentaryState.isVisible`；实现按字符串名从已加载程序集查找 `FM.Match.MatchCommentaryComponent`，再轮询新行（[MatchCommentaryAnnouncer.cs](https://github.com/GreenBeanGravy/FM26Access/blob/feed219d69dcac2243e6678618e696161c06bc56/FootballManagerAccess/MatchCommentaryAnnouncer.cs#L8-L29)，[反射定位](https://github.com/GreenBeanGravy/FM26Access/blob/feed219d69dcac2243e6678618e696161c06bc56/FootballManagerAccess/MatchCommentaryAnnouncer.cs#L109-L136)）。
- Team Talk 选项**不一定存在于 `VisualElement` 文本节点**；该项目称字符串位于屏幕元素 `BindingRoot_TeamTalkPanel` 对应的 `SI.Bindable` binding store/view-key 子树，键为 `ActionTitle`（[TeamTalkAnnouncer.cs](https://github.com/GreenBeanGravy/FM26Access/blob/feed219d69dcac2243e6678618e696161c06bc56/FootballManagerAccess/TeamTalkAnnouncer.cs#L18-L35)）。这提示 AI 对话模块需要同时准备 UI 树读取与 binding-store 读取两条路。

Dn v0.2.7 还验证了比赛层接口：

- `FM.Match.Match.m_commentaryEvents : List<FM.Match.MatchCommentaryEvent>`；
- `FM.Match.Match.m_currentLastEventIndex`；
- `FM.Match.Match.UserTeamId`；
- `SI.MatchTypes.CommentaryEventDefinitions` 与 `FM.Match.CommentaryEventDefinitionsExtensions.IsAnyTypeOfGoal/IsIllegalGoal`。

证据在 v0.2.7 source asset 的 `FM26Access.Plugin/Server/MatchBallLocation.cs`，约第 125–129、655–674 行。它主要用于声效/事件判别，不是自然语言对话本身；但证明 `FM.Match`、`SI.MatchTypes` 的 interop 类型能被插件直接引用。

### C. UI Toolkit、SI 控件与 IL2CPP 类名

以下类名均在公开源码中直接出现，建议作为本机 interop 检索清单，而不是硬编码“永不变化”的 API：

- Unity UI Toolkit：`UIDocument`、`PanelSettings`、`VisualElement`、`TextElement`、`Label`、`Button`、`Toggle`、`TextField`、`DropdownField`、`Clickable`、`FocusController`、`NavigationMoveEvent`、`ClickEvent`。
- FM/SI 框架：`FM.UI.FMNavigationManager`、`FM.UI.PanelManager`、`FM.UI.PanelHistoryManager`、`FM.UI.FMDialogHandler`、`FM.UI.ContinueManagerModule`；`SI.UI.NavigatableVisualElement`、`SI.UI.DiggableVisualElement`、`SI.UI.VirtualisedList`、`SI.UI.CascadingMenu`、`SI.UI.CascadingMenuPopup`；`SI.Bindable.Panel`、`SI.Bindable.SIButton`、`SIText`、`SICheckBox`、`SIRadioButton`、`SIDropdown`、`SIStepper`、`DialogManager`、`NotificationManager`；`StreamedTable.SelectionCell`、`StreamedObjectList`、`MessagesStreamedObjectList`。
- 公开代码显示的可调用成员包括：`FMNavigationManager.CurrentFocus`、`NavigationManager.Instance`、`SIButton.m_staticText`、`SIButton.SimulateButtonClick()`、`SIDropdown.ShowDropdown()` / `HideDropdown()` / `CloseSelfAndAllChildren()` / `TriggerSelectionEvent(int)`、`VirtualisedList.GetActiveCount()` / `Controller`。

其中 oasis 项目对 `SIButton.m_staticText` setter 做 Harmony Postfix，并用 `VisualElement.Pointer` 做缓存键（[源码](https://github.com/oasis1701/footballmanager-accessibility/blob/3c285e8f3d1f9144216bcb59815e7e3d9b3cf416/FM26Access/Patches/SIButtonTextPatch.cs#L15-L49)）；它还通过 `NavigationManager.Instance.TryCast<FMNavigationManager>()` 取原生焦点（[FocusListener.cs](https://github.com/oasis1701/footballmanager-accessibility/blob/3c285e8f3d1f9144216bcb59815e7e3d9b3cf416/FM26Access/Navigation/FocusListener.cs#L116-L135)）。**但 oasis 仓库无许可证，不能直接复制实现。**

### D. UI Toolkit / IL2CPP 的已公开工程经验

LionelFW 的 MIT ultrawide fix 是最清晰的独立证据：

- Harmony Hook `PanelSettings.ApplyPanelSettings` Postfix；Hook `Screen.SetResolution(int,int,FullScreenMode)` Prefix（[UltrawidePatches.cs](https://github.com/LionelFW/fm26ultrawidefix/blob/5dd60a2981210ff519dbdca05cd27facf966769c/UltrawidePatches.cs#L7-L33)）。
- README 明确说明 FM26 用 UI Toolkit 而非 Canvas/uGUI；`resolvedStyle` 的接口派发在 IL2CPP 可抛异常，`ve.layout`（值类型 `Rect`）更可靠；对象身份应使用 `ve.Pointer.ToInt64()` 而非 `RuntimeHelpers.GetHashCode`（[README](https://github.com/LionelFW/fm26ultrawidefix/blob/5dd60a2981210ff519dbdca05cd27facf966769c/README.md#L62-L67)）。
- `Camera.OnEnable` 被项目判断为不可 patch，改为 `LateUpdate` 每 30 帧轮询；UI 样式也因场景切换会被游戏重置而周期重施（[PanelScaler.cs](https://github.com/LionelFW/fm26ultrawidefix/blob/5dd60a2981210ff519dbdca05cd27facf966769c/PanelScaler.cs#L42-L53)）。

对 AI 对话模块的直接启示：

1. native pointer 用作短期身份键，但要在 Panel 关闭/场景切换时清理，不能跨进程持久化；
2. 避免依赖 `resolvedStyle` 等 IL2CPP 接口派发路径作为唯一可见性判断；
3. Harmony Hook 失败必须 fail-open，保留低频轮询/运行时 `AccessTools.Method` 探测作为降级；
4. 不要假设 `FindObjectsOfType<T>`、`Camera.allCameras` 等所有 Mono 下可用的反射/Unity API 在 IL2CPP 均可靠。

## 四、其他真实接口/模组的价值边界

### 摄像机 / 3D 场景

`torojoh/FM26-Camera-Mod` 是 MIT、net6、BepInEx IL2CPP 插件。它不靠 Harmony，而是注入 `ArthurRayPovBootstrap : MonoBehaviour` 并轮询：

- 场景名：`MatchPlayback`；
- 根路径：`MatchPlaybackController/MatchComponents/Match3DBuilder`；
- 球对象：`.../BallPrefab(Clone)` 或 `BallPrefab`；
- 主摄像机：`Camera.main`，降级到 `GameObject.FindWithTag("MainCamera")`；
- 玩家/教练通过 Match3DBuilder 子树的 `Animator`、`HumanBodyBones.Head` 与名字启发式识别。

证据：[ArthurRayPovMod.cs 入口和路径](https://github.com/torojoh/FM26-Camera-Mod/blob/d629354726ae12abcac4e70f00e4f66dcf1b3e5e/ArthurRayPovMod.cs#L14-L65)，[主摄像机 IL2CPP 降级](https://github.com/torojoh/FM26-Camera-Mod/blob/d629354726ae12abcac4e70f00e4f66dcf1b3e5e/ArthurRayPovMod.cs#L2269-L2287)。这对 AI 对话核心价值较低，但能证明注入持久 `MonoBehaviour`、场景轮询和失败降级的可行模式。

### AssetBundle 场景加载

`huwie3d/SceneLoader` 以反射寻找 `UnityEngine.AssetBundle, UnityEngine.AssetBundleModule`，调用 `LoadFromFileAsync`，然后用 `SceneManager.LoadSceneAsync(..., LoadSceneMode.Additive)` 加载 bundle 内场景（[源码](https://github.com/huwie3d/SceneLoader/blob/b5021283f43f1df7a0ec483aeeba6cda694b2787/MyFirstPlugin/Plugin.cs#L96-L123)，[场景加载](https://github.com/huwie3d/SceneLoader/blob/b5021283f43f1df7a0ec483aeeba6cda694b2787/MyFirstPlugin/Plugin.cs#L412-L425)）。README 同时承认 shader 变粉、灯光不可自定义（[README](https://github.com/huwie3d/SceneLoader/blob/b5021283f43f1df7a0ec483aeeba6cda694b2787/README.md#L1-L13)）。无 LICENSE，因此只把它当 POC 证据。

### 进程内数据库读取

`FMSuperScout` 的 plugin csproj 引用了 `FMGame.dll`、`FM.GamePlugin.dll`、`FM.GameConfig.dll`、`FM.UI.dll`、`SI.Core.dll`、`SI.Services.dll`、`SI.Bindable.dll`、`SI.UI.dll`、`Assembly-CSharp.dll`（[csproj](https://github.com/mavarobli/FMSuperScout/blob/32605d86088d8313c1d51be12e61a935f5464743/plugin/FMSuperScout.csproj#L23-L43)），但核心实际上是 `ReadProcessMemory` + 偏移/对象布局扫描，并明确宣称只读不写（[README](https://github.com/mavarobli/FMSuperScout/blob/32605d86088d8313c1d51be12e61a935f5464743/README.md#L19-L28)）。这种地址/偏移方案比 UI interop 更脆弱，也没有明确项目许可证，不建议用于 AI 对话 clean-room 基础。

## 五、对 FM26 AI 对话 clean-room 的建议边界

### 建议独立验证的最小接口顺序

1. 用当前游戏生成的 interop 程序集核对程序集：`FM.UI`、`SI.UI`、`SI.Bindable`、`FM.Match`、`SI.MatchTypes`、`UnityEngine.UIElementsModule`。
2. 优先运行时探测：
   - `PanelManager.OnPanelLoadedInternal` / `PanelClosed`；
   - `ContinueManagerModule.SetContinueState` 与 `ContinueFlowState`；
   - `FMDialogHandler.HandleTriggerDialogEvent` / `HandleDialogTriggerFromPlugin`；
   - `DialogManager.CloseCurrentDialogEvent`；
   - `NavigatableVisualElement.OnFocusEvent`；
   - `MatchCommentaryComponent.m_commentaryState.message`；
   - `BindingRoot_TeamTalkPanel` binding store 的 `ActionTitle`。
3. 若某 Hook 不存在，不启动侵入性猜测 patch；记录 `Application.version`、`Application.unityVersion`、程序集/方法签名，退化到 Panel 树低频扫描。
4. 文本改写前建立语义守卫：只改写可见、当前最高层对话区域；保持选项数量、稳定 ID、原始顺序、富文本标签和可点击 binding；请求超时/解析失败则原文 fail-open。

### 许可证/clean-room 规则

- **可直接借鉴实现（仍需保留版权与许可）：** GreenBeanGravy MIT、LionelFW MIT、torojoh MIT。
- **隔离阅读，不复制到非 GPL 产品：** DnDeezNuts GPL-3.0、jo13310 Arthur GPL-3.0。
- **只做事实线索，不复制代码：** oasis、SceneLoader、FMSuperScout（均未发现项目级明确许可证）。
- **不作为 PC 接口依据：** `nyongrand/fmm-editor` 是 FMM Mobile；`FMMLoader-26` 是文件型 mod manager，且 CC BY-NC-SA 4.0 带 NC。
- SI/FM 的 interop 程序集和游戏内部类本身不因第三方仓库许可证而变成第三方可再分发代码；仓库普遍也不提交这些受版权保护的 DLL。公开项目应只记录构建时本地引用方法，不分发游戏 interop 二进制。

## 六、证据局限

- 本次没有把“仓库能编译”或“注释称 live verified”冒充为本机当前 FM26 版本实测；只核对了公开源码、仓库树、Git HEAD/tag、GitHub Releases 与 Thunderstore 页面。
- 大多数仓库未声明具体 FM26 `26.x` 补丁号，因此不能据此保证对当前补丁兼容。
- `DnDeezNuts` 的主分支只保留文档；完整源码按 release 附件发布。本报告下载并检查的是公开的 `FM26Access-v0.2.7-source.zip`，对应 URL 已列出。
- GitHub 匿名 API 在调研中触发 403 rate limit，最近活动改由实际浅克隆的 Git HEAD、公开 Releases 页面机器可读时间和 Thunderstore 页面核对；未用猜测补齐缺失数据。
