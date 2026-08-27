# FM26 AI 对话模组：源码可得性、同类项目与接口调研（2026-08-27）

> 目的：判断「能否获得 AIDialogue 源码 / 参考其实现路径」，盘点全网同类项目与 FM26 接口特性，并为 clean-room 自研给出稳步推进计划。
> 方法：FM Scout 页面与作者页原文核验、GitHub 仓库/代码/用户全局检索、多仓库 LICENSE 文件逐字核验、公开源码直接读取。
> 结论先行：**未发现 AIDialogue 的公开源码，且其 DLL 无许可证，不能合法复制或分发**；但通过若干 MIT/Apache 开源 FM26 项目与通用 LLM 项目，已确认可观察、可复用的接口路径，足以支撑 clean-room 自研。

---

## 1. 能否获得 AIDialogue 源码？—— 不能，证据如下

| 核查项 | 结果 | 证据 |
|---|---|---|
| 作者身份 | `manicmillions`（FM Scout 用户名） | 下载页署名；作者页 `https://www.fmscout.com/users/manicmillions.html` |
| 作者主页 | 仅此一篇投稿（AIDialogue），无 GitHub/社交链接 | 作者页「Articles 1 entries found」 |
| GitHub 仓库检索 | `"FM26" "AI Dialogue"` → 0 个外部仓库（仅命中本项目） | GitHub 仓库搜索 API（2026-08-27） |
| GitHub 代码检索 | 独有特征串 `TacticalGranularity`、`TheSpecialOne TheProfessor TheHeavyMetal` → 0 命中 | GitHub 代码搜索 API（需登录态） |
| 分发渠道 | FM Scout 下载页、sortitoutsi 讨论页 | `https://www.fmscout.com/a-fm26-mod-ai-dialogue.html` |
| 许可证 | **无任何开源许可声明**（DLL 内无 LICENSE，页面未提及） | 下载页全文 |
| 源码托管 | 作者在 v1.5 页面只给「BepInEx 手动安装」教程，未附仓库 | 下载页「STEP 1/2/3」 |

法律含义（参考 GitHub「No License」规则）：未附许可证的代码默认**保留全部版权**，除查看/ fork 外，不得复制、修改、再分发或用于商业目的。

> 结论：AIDialogue 目前是**闭源且无授权**的第三方模组。不能把它的 DLL 反编译实现复制进我们的仓库，也不能宣称其为自研成果。参考它的正确姿势是把它当作「行为黑盒」：观察日志、配置、公开教程说明与游戏内表现，据此形成 clean-room 的行为规范与接口搜索关键字（场景名、页面名、类名），再独立实现。

---

## 2. 全网同类项目盘点（可合法参考的部分）

### 2.1 FM26 / FM 系列 BepInEx 项目（第一手 GitHub 证据）

| 仓库 | 内容 | 许可 | 对本项目价值 |
|---|---|---|---|
| `LionelFW/fm26ultrawidefix` | FM26 宽屏修复插件 | MIT | **极高**：是 FM26 + UI Toolkit 的完整 BepInEx 6 插件示例（Plugin.cs + Harmony + 轮询），README 明确「FM26 用的是 Unity UI Toolkit（PanelSettings/VisualElement/UIDocument），不是 uGUI」 |
| `GreenBeanGravy/FM26Access` | FM26 无障碍/读屏插件 | MIT | **极高**：公开源码可见其「Harmony 打补丁 + 持续轮询 UI + 读/写 UI 控件」的完整套路，是比 AIDialogue 更透明的同生态参照物 |
| `torojoh/FM26-Camera-Mod` | FM26 自定义镜头 | MIT | 中：BepInEx 插件生命周期与版本兼容的又一实例 |
| `justinlevinedotme/FMMLoader-26` | FM26 模组管理器（Tauri/React，非游戏内插件） | **GPL-3.0**（注意：README 写 CC BY-NC-SA 4.0，与 LICENSE 文件不一致，复用时需以 LICENSE 文件为准） | 低：主要是外部启动器，不是游戏内 Hook |
| `oasis1701/footballmanager-accessibility` | FM26 读屏插件（README 提及 `FMNavigationManager.CurrentFocus`） | 无 LICENSE（GitHub API 404） | 仅观察接口，**不能复制代码** |

**从公开源码直接确认的 FM26 接口事实（clean-room 可用，均为观察结论）：**

- 入口：`[BepInPlugin(GUID, NAME, VERSION)] public class Plugin : BasePlugin { override Load() }`（BepInEx 6 IL2CPP 标准写法）。
- UI 聚焦追踪：`FMNavigationManager.CurrentFocus` 在焦点变化时改变（oasis1701 README）；`NavigatableVisualElement.OnFocusEvent` 可用 Harmony Postfix 截获（FM26Access `FocusTrackingPatches`）。
- 对话框生命周期：`FMDialogHandler.HandleTriggerDialogEvent`、`HandleDialogTriggerFromPlugin`、`DialogManager.CloseCurrentDialogEvent`（FM26Access `DialogHandlerPatches`）。
- 元素枚举：`UnityEngine.Object.FindObjectsOfType<UIDocument>()` + `doc.rootVisualElement` 递归查找；识别 `CascadingMenuPopup`/`FloatingElement`/`ListPopup` 等容器。
- 文本输入控件：UI Toolkit `TextField`；写 `TextField.value` 只更新视图、**不更新 FM 数据模型**（FM26Access `TextEntryController` 注释）——这与「改写显示文本不影响原生逻辑」的行为一致。
- 持续逻辑承载方式：在 `BasePlugin.Load()` 里 `new GameObject(...).DontDestroyOnLoad(...).AddComponent<Behaviour>()`，用 MonoBehaviour 每 ~1.7 秒或每 N 帧轮询（FM26Access 焦点轮询、fm26ultrawidefix 每 30 帧重放样式）。这是 FM26 生态应对「场景切换会重置状态」的常用手段。
- 构建依赖：需要先装 BepInEx 并启动游戏一次生成 `interop` 程序集，插件工程引用 `BepInEx/core` 与 `BepInEx/interop`（FM26Access/LionelFW 的 README 均如此说明）。

### 2.2 其他 FM26 AI / LLM 模组

| 项目 | 情况 | 价值 |
|---|---|---|
| FM26 MatchDay Live Commentary Mod（sortitoutsi） | 从 OCR/Tesseract 读取屏幕改为 **BepInEx 直连 FM26 引擎**读取比赛数据（多家报道）；**闭源**，但证明了「BepInEx 读引擎数据」路线可行 | 中：印证接口路线；不能复制 |
| FM26 AI Dialogue 之外的对话改写模组 | 未检索到第二款 | — |

### 2.3 通用「游戏 × LLM」开源项目（跨游戏参考架构）

| 仓库 | 许可 | 可借鉴 | 不可照搬 |
|---|---|---|---|
| `art-from-the-machine/Mantella`（老滚/辐射4） | MIT | 对话历史/上下文管理、STT→LLM→TTS 流水线、角色一致性 | FM 不是第一人称自由语音场景；接口不同 |
| `undreamai/LLMUnity` | Apache-2.0 | 本地 LLM 推理、**结构化输出（grammar）**、对话历史存取、RAG | 它是「Unity 引擎内 SDK」，FM26 是 IL2CPP 外部注入，不能直接引用 |
| `lschiweck/LLM-NPC-Agents` | Apache-2.0 | 多智能体上下文注入、Game Manager 叙事编排、WebSocket 前后端分离 | 它的核心在 Python 后端 + WebSocket；FM 内改文本更适合进程内 HTTP |

架构借鉴要点：**LLM 只负责「理解和表达」，游戏状态变更必须由确定性桥接层映射到原生动作**（Mantella 把对话选择映射回游戏内选项，LLM-NPC-Agents 用 Game Manager 注入受控上下文），这正是我们既定的安全边界。

---

## 3. FM26 游戏接口特性（供自研设计）

- **引擎**：Unity 6000.0.52f1 + IL2CPP（x64）。游戏编译为原生代码，无源码可见的托管程序集，须经 BepInEx + Il2CppInterop 生成的 interop 包装访问游戏类型。
- **UI 体系**：UI Toolkit（`PanelSettings` / `UIDocument` / `VisualElement`），**不是 uGUI/Canvas**；因此 `CanvasScaler` 之类修复不适用，`resolvedStyle` 在 IL2CPP 下可能静默抛异常，`ve.layout`（Rect 结构）更可靠（fm26ultrawidefix README 实测经验）。
- **官方 mod 能力边界**：官方仅提供 Pre-Game/In-Game Editor、数据/皮肤/图形资产等**静态** mod 能力；官方 **Editor API 不含运行时注入/对话 Hook**。运行时对话改写只能走社区 BepInEx 注入路线。
- **可观察 Hook 面（公开源码证据）**：见 §2.1 列表——焦点、对话框生命周期、UI 元素枚举、TextField。
- **AIDialogue 已知行为（黑盒观察 + 兼容性分析，勿作为源码复制）**：按页面类型（一对一谈话/球员+经纪人会议/队会/发布会/隧道采访/更衣室讲话）组织不同提示词；把「thinking…」占位符写回文本框，请求完成后回填改写文本；支持 Provider 为 groq/openrouter/google/openai-compatible，含 Auto 模型、语言、个性特质（1-5）与 Archetype 预设；限流时显示 `[Rate limited]` 并暂停改写；断网/错误回退原文本（fail-open 行为由下载页 FAQ「The text isn't changing? / AI error / 401」与行为推断，需在自研中显式实现并测试）。

---

## 4. 合规边界（clean-room 必须遵守）

1. **AIDialogue.dll 无许可**：不能复制其代码/反编译产物进公开仓库；反编译仅限本机行为理解。
2. **可合法参考**：MIT 的 FM26Access / fm26ultrawidefix / FM26-Camera-Mod；Apache-2.0 的 LLMUnity；MIT 的 Mantella。引用他人代码须保留版权声明与 LICENSE。
3. **LGPL 传染注意**：BepInEx（LGPL-2.1）、Il2CppInterop（LGPL-3.0）、HarmonyX（LGPL-3.0）通常以「独立插件通过其公开 API 动态引用」的方式合规使用（不静态链接、不修改库本体），但发布前应由我们自己复核链接方式与声明义务。
4. **无 LICENSE 的仓库**（如 oasis1701/footballmanager-accessibility）只能阅读行为/接口，不复制代码。
5. **FMMLoader-26 许可证矛盾**：README 标 CC BY-NC-SA 4.0、LICENSE 文件为 GPL-3.0，且含「AI 生成代码实验」；仅作参考，避免引入到我们的 MIT 仓库。
6. **游戏侧**：FM26/Unity 的 EULA 与技术使用条款未授予运行时注入权限；本项目为个人研究，默认停用、不进游戏目录，且不声称官方支持。

---

## 5. 稳步推进计划（自研最小插件 → 完整对话改写）

里程碑符号：**P = 必须依赖本机 FM26+BepInEx 环境才能验证的实验**；L = 语言/网络无关。整体边界始终是「LLM 负责理解与表达，确定性代码负责游戏状态；任何失败 fail-open 回 FM 原文」。

| 阶段 | 内容 | 出口判据（可验证） | 依赖 |
|---|---|---|---|
| L0 基建 | 仓库已有 `mod_manager.py`（Kit 启停）、`benchmark_openai.py`（脱敏延迟）、`test_mod_manager.py`；补 `docs/` 与 LICENSE 核对 | 全部单元测试通过；文档入库 | — |
| P1 构建环境 | 本机建 BepInEx 6 IL2CPP 插件工程，引用本机生成的 interop；interop/DLL 全部 `.gitignore` | `dotnet build` 产出 DLL，且工作区无版权二进制 | Kit（本机 payload）+ be.755 |
| P2 最小可加载插件 | 空插件：`[BepInPlugin]` + `Load()` 写日志 | 游戏内 `LogOutput.log` 出现加载行；禁用后游戏正常 | P1 |
| P3 只读 UI 探针 | 枚举 `UIDocument.rootVisualElement`，按已知容器类型（`CascadingMenuPopup`、`FloatingElement`、`ListPopup` 等）分类；**不修改任何 UI** | 进入谈话/发布会页，日志打印页面类型与文本元素树 | P2 |
| P4 确定性本地改写 | 纯本地：把「选项文本」按规则替换（如加前缀/句式），**不联网** | 游戏内可见替换且点击后原生效果正常；关闭插件即回原文 | P3 |
| P5 异步 LLM + fail-open | 接 OpenAI-compatible API；异步避免阻塞 UI；超时/429/5xx/非法 JSON 一律回原文 | 手工 + 注入故障（断网/错误 key/超时）回归表全过 | L0 延迟探针、P4 |
| P6 场景上下文与结构化输出 | 按场景注入上下文（结果、士气、等级、关系等可读信息）；要求结构化 JSON 并校验「选项数/顺序/语义」 | 校验失败回退；单测覆盖解析器 | P5 |
| P7 体验工程 | 首 token/总耗时/P50/P95 记录、流式显示、结果缓存、熔断；模型路由与并发上限 | 中位数延迟显著低于现状（10s+），报告量化对比 | L0 探针、P6 |
| P8 中文场景回归与版本矩阵 | 简中界面/中英切换回归；FM26 小版本更新后的 Hook 兼容检查 | 回归清单全绿；版本变更记录 | P7 |
| P9（可选）自由输入 | 「LLM 意图识别 → 确定性原生动作映射 → 用户确认」；不直接改士气/承诺/合同/存档 | 动作白名单 + 确认 UI + 回滚；未确认不改状态 | P8 |

**P0 判定**：本计划第一目标是证明「clean-room DLL 能被 Chainloader 加载」+「只读观察一个稳定 UI 生命周期事件」+「退出页面不访问已销毁对象」+「禁用插件游戏正常」——即 P2/P3 完成即打通闭环，P4 起才进入可玩功能层。

**低延迟基线（既有实测）**：`gpt-5.4-mini` 约 1.4–1.8s；DeepSeek V4 Flash 约 10.4s；豆包 Seed Code 约 25–48s。P7 前按此选择测试模型，并补首 token/流式数据。

---

## 6. 证据清单（sources-ledger.json）

[1] FM Scout AIDialogue 下载页（作者、版本历史、FAQ、行为说明）
[2] FM Scout 作者页 manicmillions（无源码链接）
[3] GitHub `GreenBeanGravy/FM26Access`（MIT，源码）
[4] GitHub `oasis1701/footballmanager-accessibility`（无 LICENSE，README 接口线索）
[5] GitHub `justinlevinedotme/FMMLoader-26`（GPL-3.0 LICENSE）
[6] GitHub `LionelFW/fm26ultrawidefix`（MIT，UI Toolkit/IL2CPP 实测经验）
[7] GitHub `huwie3d/SceneLoader`（无 LICENSE）
[8] GitHub `torojoh/FM26-Camera-Mod`（MIT）
[9] BepInEx 文档：创建 IL2CPP 插件工程
[10] BepInEx 文档：Unity IL2CPP 安装
[11] GitHub `BepInEx/BepInEx`（LGPL-2.1）
[12] GitHub `BepInEx/Il2CppInterop`（LGPL-3.0）
[13] Harmony 文档：Patching 机制
[14] GitHub `art-from-the-machine/Mantella`（MIT）
[15] GitHub `undreamai/LLMUnity`（Apache-2.0）
[16] GitHub `lschiweck/LLM-NPC-Agents`（Apache-2.0）
[17] sortitoutsi FM26 MatchDay Live Commentary（BepInEx 直连引擎报道）
[18] Thunderstore BepInExPack FootballManager26（BepInEx 6 IL2CPP 分发）
[19] choosealicense.com / no-permission（无许可证代码的默认权利规则）
