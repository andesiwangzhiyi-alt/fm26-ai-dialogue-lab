# FM26 运行时注入 / 文本 Hook 技术设计依据与合规边界

**调研日期**：2026-08-27
**目标**：FM26（Unity 6000.0.52f1 IL2CPP x64）运行时文本 Hook 的官方/一手资料核实；BepInEx 6、Il2CppInterop、Harmony、Unity UI Toolkit 的接口层次、许可证/维护状态、更新脆弱点与最小验证实验。
**性质**：只调研，不写生产代码。
**数据来源**：克隆三个上游仓库源码（`C:\Users\25671\fm26_research_sources\{BepInEx,Il2CppInterop,Harmony}`，git HEAD 时间戳见各节）+ 官方文档抓取 + GitHub Release Atom + NuGet + 官方法源。

---

## 1. 结论摘要

- 技术路径**可行且是标准做法**：BepInEx 6（IL2CPP 分支）→ Il2CppInterop（proxy assembly 生成 + runtime 桥接 + Harmony detour 后端）→ Harmony 补丁 → 通过 `UIDocument.rootVisualElement` + `UQuery` + `RegisterCallback` 操作运行时 UI Toolkit 树。三条候选线索（`SIText.SetFinalText`、`FMNavigationManager.CurrentFocus`）**无法从公开源核实**（无任何公开命中文档），只能作为运行时观测假设。
- **全部四层上游均活跃维护**；许可证：BepInEx = LGPL-2.1，Il2CppInterop = LGPL-3.0，Harmony = MIT，Unity UI Toolkit = 引擎内建（Unity 专有 + 部分包为 UCL）。**你的插件/修改物必须满足 LGPL-2.1/3.0 的再分发义务（源代码提供、许可证告知），Harmony/MIT 无此义务。**
- 合规上：FM26 EULA 明确"除法律允许外不得 reverse engineer / decompile / disassemble / modify / 创建 derivative works"，且注明 Denuvo Anti-Tamper（"可能"被保护）。EU（及英国 CDPA 50B）存在**法定互操作例外**，但**合同条款构成独立且更高的现实风险**——结论：技术可做、分发与商用高风险。详见 §5。

---

## 2. 技术栈接口层次（自上而下，全部一手核实）

### 2.1 BepInEx 6 —— IL2CPP 启动器
- **分发形态**：BepInEx 6 目前**无稳定版**（最新 tag `v6.0.0-pre.2`，2024-08-27）；IL2CPP 构建**仅通过 Bleeding Edge 构建**提供（`Unity.IL2CPP-win-x64`，解压到游戏根目录，首跑生成 `BepInEx/config` 与 `LogOutput.txt`）。官方文档原文："Builds for this guide are only available via **Bleeding Edge** builds! … Unity.IL2CPP-win-x64 for games with 64-bit executables"。BepInEx 5 处于 LTS 模式（最后发布 v5.4.23.5，2026-02-08），**不支持 IL2CPP**。
- **注入机制（源码证实，`IL2CPPChainloader.cs`）**：native detour 挂 `il2cpp_runtime_invoke`；在 `Internal_ActiveSceneChanged`（场景激活）回调内一次性初始化：加载 GameAssembly → `SetupUnityLogging` → `Il2CppInteropManager.PreloadInteropAssemblies` → `Execute()` 加载插件；随后**卸载该 detour**。
- **插件 API（`BasePlugin.cs`，IL2CPP 运行时）**：`Load()`（抽象）、`Config`、`Log`、`AddComponent<T>()`（向 Unity 场景注入 MonoBehaviour，自动 `ClassInjector.RegisterTypeInIl2Cpp`）。**无 `Unload`（仅 .NET 变体有）**。
- **IL2CPP 配置项（`Il2CppInteropManager.cs`）**：`IL2CPP.UpdateInteropAssemblies`（默认 true，游戏/框架升级后自动重生成 interop）、`UnityBaseLibrariesSource`（默认从 `unity.bepinex.dev` 按 Unity 版本下载 managed base libs）、`ScanMethodRefs`（64 位默认开，xref 分析死方法）、`IL2CPPInteropAssembliesPath`、`GlobalMetadataPath`（默认 `{GameDataPath}/il2cpp_data/Metadata/global-metadata.dat`）。

### 2.2 Il2CppInterop v1.5.3 —— 桥接层（核心）
- **两条产品线（README 原文）**：① Cpp2IL 输出 → 生成 .NET proxy assembly（`Il2CppInterop.Generator` / CLI `il2cppinterop generate`）；② 运行时库在 CoreCLR 内操作 Il2Cpp 对象（泛型、数组、对象创建）。曾 fork 自 knah/Il2CppAssemblyUnhollower，legacy 分支名 `legacy-unhollower`。
- **proxy assembly 语义（Command-Line-Usage.md 原文）**："mimic the original game assemblies in structure, but use Il2CppInterop to forward all calls to the Il2Cpp runtime … almost like a standard UnityMono game"。**这是把 FM26 私有类型（SIText、FMNavigationManager 等）变为"可编译引用"的唯一官方通道**——它们在 BepInEx/interop 下以 `Assembly-CSharp` 等 proxy 形式出现。
- **detour 后端（`BepInEx/Runtimes/Unity/BepInEx.Unity.IL2CPP/Hook/Il2CppInteropDetourProvider.cs` + `Il2CppInterop.HarmonySupport/Il2CppDetourMethodPatcher.cs`）**：`Il2CppInteropRuntime.Create(..., DetourProvider=Il2CppInteropDetourProvider)` + `.AddHarmonySupport()`。补丁流程：读生成方法上的 `NativeMethodInfoPtr_<name>` 静态字段得到原生函数指针 → `INativeDetour.Create(original, unmanagedDelegate)` 挂原生 trampoline → 把 Harmony 的 prefix/postfix/transpiler 应用到被拷贝的 DMD（`HarmonyManipulator.Manipulate`）。源码注释明言从 managed 侧调用"goes through three times as much interop conversion as it needs to"（性能损耗点，2026-06 曾回滚一项"managed detour"优化，见 v1.5.3 release）。
- **类注入（Class-Injection.md，一手）**：`ClassInjector.RegisterTypeInIl2Cpp<T>()`；managed 侧构造用 `DerivedConstructorPointer<T>()` + `DerivedConstructorBody(this)`；**caveat：注入对象归 IL2CPP GC 管，可能被提前回收（ObjectCollectedException）；自引用可能造成跨域泄漏**；注入类仅有限成员暴露给 IL2CPP（无 property/event/static 方法）。
- **Unity 6 支持状态**：git HEAD `81a6f78`（2026-07-08）"Fix AccessViolationException when scanning Unity 6 modules with protected memory pages (#267)"——**Unity 6 是显式维护目标**。

### 2.3 Harmony 2.4.2 —— 补丁 DSL
- 官网文档（harmony.pardeike.net / 仓库 Documentation）一手确认补丁类型语义：
  - **Prefix**：原方法前执行；改入参、设结果、`return false` 跳过原方法；`__state` 与 postfix 共享状态。
  - **Postfix**：原方法后执行；改 `__result`；**官方推荐"尽可能用 postfix，兼容性最好"**；pass-through postfix 支持 `IEnumerable<T>` 结果改写。
  - **Transpiler**：编译期改写 IL 指令流；Finalizer：异常处理；Reverse Patch / Infix（2.4 新增 inner-prefix/postfix，`[HarmonyInfixPrefix]` 等）。
  - **官方提醒的脆弱点**：泛型 patch 实验性；**方法被内联时补丁不生效**；"Harmony works only in the current AppDomain"。
- **版本**：NuGet `Lib.Harmony` 最新 2.4.2（2025-11-13，支持 .NET 10，升级 MonoMod.Core v1.3.3）；`Lib.Harmony.Thin` 供自带依赖。与 Il2CppInterop.HarmonySupport 配套的是 Harmony **Public.Patching 扩展点**（`MethodPatcher`/`PatchManager.ResolvePatcher`），非默认内存补丁。

### 2.4 Unity UI Toolkit（Unity 6.0 / 6000.0）—— 运行时 UI 层
官方 6000.0 文档一手确认：
- **入口**：`UIDocument.rootVisualElement`（"The root visual element where the UI hierarchy starts"）——每个 UIDocument 一棵树，运行时与编辑器同一套 API。
- **查找**：`UQuery`/`Q` 扩展（按 name / USS class / C# type / predicate，零分配设计）。
- **文本**：`TextElement.text`（"Changing this value will implicitly invoke the INotifyValueChanged.value setter, which will raise a ChangeEvent<string>"）——**这是 Hook 文本的最底层、最稳入口**。
- **事件**：`RegisterCallback<TEvent>`（trickle-down → bubble-up 两阶段；`Event.currentTarget`/`Event.target`；同回调同相位只能注册一次）；`AttachToPanelEvent`/`DetachFromPanelEvent`（元素挂/离 panel 时触发，**可用来感知新 UI 视图诞生，从而定位 FM26 的"当前屏幕"**）；Panel = 运行时 UI 的根容器（对标 UGUI Canvas）。
- 官方"Runtime UI"章节明确运行时可编程构建/操纵视觉树（UIE-get-started-with-runtime-ui、UIE-UQuery、UIE-Panel-Events、UIE-Runtime-Event-System）。

### 2.5 候选 FM26 线索核实
- **`SIText.SetFinalText`**：公开检索 **0 命中**（web_search / 全英检索均无）。`SetFinalText` 不是 Unity 公开 API，应为 FM26 自有类型上的最终文本写入方法。**只能通过 §6 验证实验在生成的 proxy 里确认**。
- **`FMNavigationManager.CurrentFocus`**：同样 **0 公开命中**。命名暗示 SI 自研的 UI 导航单例（持有当前聚焦元素）。Unity 官方有 `FocusController.focusedElement`/`FocusInEvent` 体系可作对照锚点。

---

## 3. 许可证与维护状态（一手核实）

| 组件 | 版本（核实时间 2026-08-27） | 许可证（仓库 LICENSE 文件） | 维护状态 |
|---|---|---|---|
| BepInEx | master 6.0.0-pre.2 后（BE 构建）；5.x LTS v5.4.23.5 (2026-02-08) | **LGPL-2.1** | 活跃；IL2CPP 仅 BE 构建 |
| Il2CppInterop | **v1.5.3**（2026-06-20；NuGet 亦发布）；git HEAD 2026-07-08 | **LGPL-3.0** | 活跃，明确维护 Unity 6 |
| Harmony | **2.4.2**（2025-11-13，NuGet） | **MIT** | 活跃 |
| Unity UI Toolkit | 引擎内建（Unity 6.0）；`com.unity.ui` 为 UCL/专有 | 专有（Unity ToS） | 随引擎版本演进 |

**许可证工程含义**：
- LGPL-2.1（BepInEx 本体）/ LGPL-3.0（Il2CppInterop）：**单独分发修改版**时需提供源码并注明；"在未修改前提下将库作为共享库使用"（应用侧）义务较轻，但跨域/静态链接场景建议咨询。
- Harmony MIT：零再分发义务。
- **风险最小化建议**：插件源码本身（引 BepInEx/Il2CppInterop 的 API 面）不构成"基于库的衍生作品"判断请找授权律师确认——实践上 BepInEx 生态（Mono/IL2CPP 数千插件）均以私有/独立源码分发，未要求开源插件。

---

## 4. 更新脆弱点（升级 = 断点）

1. **游戏更新触发 interop 重生成**：`UpdateInteropAssemblies=true` 时按 GameAssembly+unity-libs hash 检测变化并重跑 Cpp2IL+Generator；类型/方法被剥离、改名、内联都会改变 proxy 面 → **编译期引用（SIText/SetFinalText/FMNavigationManager.CurrentFocus）在更新后可能失配**。缓解：xref（ScanMethodRefs）+ DeobfuscationMap + 以**反射/弱签名解析**而非强类型引用访问 FM26 私有 API。
2. **`NativeMethodInfoPtr_*` 命名与生成器 ABI**：detour 依赖该字段与原生指针签名（值类型 store 指令宽度、bool=byte 等映射，见 Il2CppDetourMethodPatcher 源码注释）；Il2CppInterop/Generator 升级可能改变生成形态。
3. **BepInEx 6 无稳定版**：master 处于破坏性 API 变更阶段（pre.2 公告明确"builds after be.697 will bring many breaking API changes"）；锁定具体 BE 构建号并随上游跟踪。
4. **Unity 版本漂移**：UI Toolkit 事件/查询 API 在 6000.x 内小步演进；FM26 锁定 6000.0.52f1，若未来 FM 升级到 6000.1+ 需回归。
5. **内联/剥离**：Harmony 官方警告"方法被 inlined 则补丁不生效"——`SetFinalText` 若被 JIT 内联需 fallback（transpiler 或改打 `TextElement.text` setter 这类非内联公共 API）。
6. **反作弊/防篡改**：EULA 声明 Denuvo Anti-Tamper（"may"）。**BE 已观察到游戏内可挂载**（IFM 已可用，说明无硬墙或已绕过），但每次游戏更新需复测注入链是否被 TPM 阻断。

---

## 5. 合规边界（一手法源，非法律意见）

### 5.1 合同层面（对用户有约束力，风险最高）
- **FM26 EULA（privacy.sega.com/en/fm_eula，一手全文）**：
  - §2：个人、非商业、一次性安装许可（"solely and exclusively for your personal and non-commercial use"）。
  - §7(e)：**"reverse engineer, derive source code, modify, decompile, disassemble, copy, or create derivative works of the Product, in whole or in part, except where permitted by law"**——明文禁止，但自带"except where permitted by law"限定词。
  - §7(f)：禁止创建"mimic data or functionality in the Product unless such functionality is provided to you in the Editors"。
  - §18：Denuvo Anti-Tamper 告知（安装、限装、在线激活）。
  - **Schedule 2 Modding Terms（一手全文）**：Mod 仅限通过 SEGA 提供的 **Modding Tools** 创建并在 **SEGA 认可的 Modding Libraries**（Steam Workshop / mod.io 等）发布；禁商用；SEGA 获得 Mod 的不可撤销全球免许可使用授权；**指明"SEGA prohibits the creation of Mods for certain games"**——FM26 是否在该列表属事实问题，需查 SEGA Modding Page 确认。
  - 结论：**运行时注入补丁 + 分发 + 商用，三重踩线；仅个人本地实验最接近"灰色"**。
- **英/欧法定权利冲突**：英国版权法（CDPA 1988 s.50B）与 EU 2009/24/EC 赋予合法使用者在**互操作**目的下的法定 decompile 例外，且**合同不得排除**（CDPA s.296A）——EULA 的"except where permitted by law"即为该法定保留。但**主张法定例外需证明互操作目的（与独立程序交换数据）**，纯文本改写在严格解释下不一定落入互操作定义。

### 5.2 法律层面（EU/UK 法域）
- **2009/24/EC**（EUR-Lex 一手页面）：recital (14) "A person having a right to use a computer program should not be prevented from performing acts necessary to **observe, study or test** the functioning of the program, provided that those acts do not infringe the copyright in the program"；Art.6 允许为互操作**decompile**，但所得信息"shall not be used for goals other than to achieve the interoperability of the independently created computer program"。
- **CJEU SAS Institute (C-406/10, 2012)**：**功能、编程语言、数据文件格式不受版权保护**——黑盒观察+独立实现的思路有判例支撑。
- **CJEU Top System (C-13/20, 2021)**：合法购买者可为**修正错误**decompile，但结果只能用于修错。
- **美国 17 U.S.C. §1201(f)（law.cornell.edu 一手全文）**：互操作逆向豁免——合法用户可为"identify and analyze … elements … necessary to achieve interoperability of an **independently created computer program**"而规避技术措施；信息可共享给他人"solely for the purpose of enabling interoperability"。**关键词：independently created**（清室产物）与**solely for interoperability**。

### 5.3 清室（clean-room）边界实践（基于以上法源推导）
- **允许**：黑盒观察（观察程序行为/输入输出，SAS 判例）、为互操作解译接口信息、基于规范独立实现。
- **风险/禁止**：直接复制/分发反编译产物；超出互操作目的使用；商业分发（EULA+版权）；绕过 Denuvo 或任何 TPM 后分发规避工具（§1201(f)(2) 仅限为互操作开发手段，且共享受限于互操作目的）。
- **工程化落点**：① 用"行为契约"（可观察 UI 树/文本/事件）作为规范来源；② 实现层完全独立编写，**不复用任何反编译源文件**；③ 产物仅个人/测试分发，标注非官方；④ 不触碰 Denuvo，hook 走公开 managed 面（interop proxy）。

---

## 6. 最小验证实验（先验证、后建系统）

**目标**：用最小插件证明"文本 Hook 链路"在 FM26 真实可跑，并把三个候选线索从"假设"变"观测"。

1. **环境**：BepInEx 6 BE 构建（Unity.IL2CPP-win-x64，锁定构建号）；Steam 启动参数指向 `run_bepinex`（官方文档给的 Steam 配置步骤）；首跑生成 interop。
2. **探针 A（确认树可达）**：`BasePlugin` + `AddComponent<ProbeBehaviour>()`；`Start()` 中 `Resources.FindObjectsOfTypeAll<UIDocument>()` 枚举所有 `rootVisualElement`，`panel` 非空即验证 UI Toolkit runtime 树可枚举；对根做 `Query<TextElement>()` 统计文本元素数量，日志输出。
3. **探针 B（文本 Hook 链路）**：Harmony postfix 打在 `TextElement.set_text`（proxy 里生成的 setter）上，`__value`/`__instance.text` 写日志——**零 FM26 私有依赖**，验证 Harmony→Il2Cpp detour→managed 回调全链路；顺带验证 §2.3 的"postfix 最稳"建议。
4. **探针 C（FM26 私有类型）**：反射式扫描 proxy 程序集（避免强类型引用）：找 `SIText`（是否继承 TextElement、有无 `SetFinalText(string)`、其 IL 是否调 `set_text`）、`FMNavigationManager.CurrentFocus`（getter 类型）。若命中则记入观测报告，并顺手在 `CurrentFocus` getter 上做 Harmony postfix 验证导航事件流。
5. **通过判据**：A 有输出（UI 树存在）→ B 有文本变化日志（hook 链路通）→ C 类型存在与否给出**确定结论**（是/否/被剥离），并把候选线索升级为受支持设计依据或作废。

---

## 7. 资料来源（一手）

**上游源码/发布（已克隆/抓取）**
- github.com/BepInEx/BepInEx（LGPL-2.1 LICENSE；git HEAD 2026-06-28；releases.atom：v5.4.23.5 2026-02-08、v6.0.0-pre.2 2024-08-27）
- github.com/BepInEx/Il2CppInterop（LGPL-3.0 LICENSE；git HEAD 2026-07-08；releases.atom：v1.5.3 2026-06-20）
- github.com/pardeike/Harmony（MIT LICENSE；git HEAD 2026-08-15；releases.atom：v2.4.2 2025-11-13）
- docs.bepinex.dev/master/…/installation/unity_il2cpp.html（BE 构建限定原文）
- harmony.pardeike.net 与仓库 Documentation/（patching、patching-prefix/postfix）
- Il2CppInterop/Documentation/{Command-Line-Usage,Class-Injection,Integration-API,Injected-Components-In-Asset-Bundles}.md
- NuGet API：Lib.Harmony 2.4.2 / Il2CppInterop.Runtime 1.5.3

**Unity 官方文档（6000.0，已抓取正文）**
- ScriptReference/UIElements.TextElement-text.html；UIElements.UIDocument-rootVisualElement.html
- Manual/UIE-UQuery.html；UIE-Events-Handling.html；UIE-Panel-Events.html；UIE-get-started-with-runtime-ui.html

**法源（一手或官方页面）**
- privacy.sega.com/en/fm_eula（FM26 EULA 全文，含 §7(e)、§18 Denuvo、Schedule 2 Modding Terms）
- eur-lex.europa.eu/eli/dir/2009/24/oj/eng（recital 14 / Art.6 片段；**EUR-Lex 与 legislation.gov.uk 在本机网络不可直接抓取全文，仅取得官方索引片段**——全文请以链接核验）
- law.cornell.edu/uscode/text/17/1201（§1201(f) 全文）
- CJEU C-406/10 SAS（EUR-Lex CELEX:62010CJ0406）、C-13/20 Top System（CELEX:62020CJ0013）——以官方检索片段引用

**未核实项（明确标注）**
- `SIText.SetFinalText` 与 `FMNavigationManager.CurrentFocus` 无任何公开命中 [unverified]
- FM26 是否在 SEGA 禁止 Mod 的名单上 [unverified，需查 SEGA Modding Page]
- Denuvo 在 FM26 实际是否启用/生效 [unverified]
