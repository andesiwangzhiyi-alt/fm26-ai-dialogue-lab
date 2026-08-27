# 开源游戏 LLM 对话/角色交互架构：FM26 复用筛选

## 结论先行

**最值得 FM26 采用的不是单一仓库，而是组合架构：**

1. **游戏内薄桥接层：**参考 FM26Access 已验证的 `BepInEx 6 + Unity IL2CPP interop` 路线，只负责读取当前 UI/会话状态、提交请求、应用结果；不要在 Unity 主线程内跑模型。[27]
2. **外部对话编排服务：**借鉴 Mantella 的“结构化游戏状态 → Context → LLM/TTS → 结构化动作响应”分层，但应 clean-room 重写，因为 Mantella 是 **AGPL-3.0**，不宜把其代码直接并入计划采用宽松许可证或闭源分发的 FM26 插件。[1][2]
3. **许可友好的通用组件：**优先从 LLMUnity（Apache-2.0）借鉴 Unity/C# 客户端、历史溢出与取消/重试；从 Mindcraft（MIT）借鉴进程看门狗、动作超时、循环检测、分层记忆与多供应商适配。[8][9][16]
4. **默认安全策略：**FM26 第一阶段应只“改写现有游戏对话文本/选项”，严格保持选项数量、标签和语义；任何超时、空响应、解析失败或熔断都原文回退，且绝不执行动作。

## 项目核验与能力矩阵

| 项目 | 许可证 / 活跃度 | 上下文提取 | 对话历史 | TTS | 动作 / 意图映射 | 故障回退 | 对 FM26 价值 |
|---|---|---|---|---|---|---|---|
| **Skyrim/Fallout 4 Mantella** | **AGPL-3.0**；检查到最新提交为 2026-07-16，仍活跃。[2][7] | 游戏侧传入结构化 Actor 与 Context；包含地点、时间、天气、事件、装备、敌对/战斗、关系、附近 NPC 和视觉提示，并只在变化时追加部分事件。[3] | 按 `world_id + 角色/ref_id` 保存完整 JSON 会话；另生成角色记忆摘要。Prompt 超限时依次丢弃摘要、bio，而不是无界增长。[3][4] | Piper、XTTS、xVASynth、OpenAI-compatible；支持角色级覆盖、缓存、流式首句。角色 TTS 初始化/合成失败可退到默认 TTS；最终失败返回无音频错误句。[1][6] | 旧版关键词解析 + 新版 function calling；动作由 JSON 定义，按游戏/单人/多人/附近角色动态过滤，校验 schema、实体名和 ID，跳过未知/不可解析动作并过滤上一轮重复调用。[5] | 角色级 LLM/TTS 覆盖失败退默认；动作解析异常跳过；TTS 最终失败不阻断文本对象。但它不是“原游戏文本 fail-open”架构。[5][6] | **架构参考第 1**：Context DTO、sidecar、动作白名单和 TTS adapter 最完整；**代码复用受 AGPL 限制**。 |
| **Minecraft Mindcraft** | **MIT**；检查到最新提交为 2026-06-09，活跃。[9][15] | Prompt 占位符实时注入 `stats + entities + nearbyBlocks + inventory + currentAction + command docs`，来源是 Mineflayer 的确定性 API，而非让 LLM猜世界状态。[10] | 最近 turns；达到阈值后每 5 条压缩为最多 500 字符的自然语言 memory，同时追加完整历史归档；memory/turns/任务状态可持久化并在重启后恢复。[11] | 系统 TTS 或 OpenAI/Google；异步队列提前取音频并顺序播放。远程 TTS 出错会跳过该条、继续队列，**不会自动降级到系统 TTS**。[14] | 固定 `!command` 技能为主，另有默认关闭的动态代码生成；ActionManager 提供中断、分钟级超时、快速循环/无限循环检测。[8][12] | 对话最多重试 3 次并丢弃过时响应；模型上下文超限时部分 provider 会删最旧 turn 重试；子进程异常可带记忆重启，过快崩溃则停止重启，防止 crash loop。[10][13] | **韧性参考第 1**：看门狗、超时、循环检测、历史分层极有价值；Mineflayer 和动态代码不可搬。 |
| **Unity LLMUnity** | **Apache-2.0**；检查到最新提交为 2026-04-29；README 声明测试 Unity 2021 LTS–Unity 6，仓库代码含 IL2CPP 分支。[16][17][21] | **没有 FM/游戏语义提取器**；由宿主传 prompt。自带本地/远程 LLM、RAG/ANN，可由 FM 桥接层喂入检索后的只读知识。[16] | `List<ChatMessage>`；JSON 保存至 `persistentDataPath`；上下文溢出策略可选 None/Truncate/Summarize、目标占用比例和滚动摘要。[18] | **无内置 STT/TTS**。 | 用 GBNF/JSON schema 约束输出；示例把输出限制为函数名后反射调用。示例适合说明 grammar，不足以作为生产动作安全层。[19][20] | 远程连接支持可配置重试；聊天、保存、加载均捕获异常并记录，支持 Cancel；但 Chat 异常只返回空字符串，没有原文回退、熔断或供应商切换。[18][19] | **可直接借鉴代码第 1**：C#/Unity、历史溢出、取消/远端重试；仍需自建 FM context、TTS 和 fail-open。 |
| **Interactive LLM Powered NPCs（跨游戏/Cyberpunk 示例）** | **MIT**；检查到最后提交为 2024-03-22，当前应视为低活跃原型。[23][26] | 不注入游戏内部状态；通过屏幕抓取/人脸识别识别 NPC，并组合静态 world/bio、公共与角色向量库、玩家摄像头情绪。[22] | 每角色 `conversation.json`；超过 500 token 后由 LLM 摘要写入 Chroma，再清空短期对话。[24] | Edge-TTS + SadTalker 口型/脸部视频，再用覆盖窗口合成到画面。[22][25] | **未见游戏动作/意图执行层**，仅生成对话和视听覆盖。 | 检查的核心链路中未见统一 timeout/retry/circuit breaker；大量 notebook、CV、视频生成和外部依赖导致失败面很大。[22][25] | 仅借鉴“无需内部 API 的视觉兜底”和每角色资料打包；不应作为 FM26 主架构。 |

## 推荐给 FM26 的目标架构

### 1. 两进程、强边界

- **FM26 插件（C# / BepInEx / IL2CPP）**：只做 UI/场景识别、当前对话节点提取、稳定 ID 映射、结果应用和原文缓存。FM26Access 已证明这条加载与 interop 路线可行，但其游戏程序集引用是版本相关且不随仓库分发。[27]
- **本地 sidecar**：Provider adapter、prompt、history、semantic guard、TTS、缓存、熔断、脱敏日志。接口使用版本化 JSON DTO；插件与 sidecar 任一升级失败都不应阻止 FM 继续运行。

### 2. 上下文采用“确定性快照 + 增量事件”，不要屏幕猜测

建议 DTO 至少包含：`saveId/threadId/sceneType/dialogueType`、参与者稳定 ID 与角色、原始选项数组、当前赛季日期、俱乐部/比赛/媒体场景，以及可选的士气、关系、比赛结果等已验证字段。像 Mantella 一样只发送变化事件，并设严格 token 预算；视觉/OCR只做诊断兜底，不能成为事实源。[3][22]

### 3. 三层历史

- **L0 当前轮：**原始选项、选择结果与短窗口 turns。
- **L1 摘要：**按 `存档 + 场景线程 + 人物` 滚动摘要，借鉴 Mindcraft 的“短窗口压缩 + 完整归档”和 LLMUnity 的 overflow 策略。[11][18]
- **L2 审计日志：**只记脱敏 request hash、原文、结果、模型、耗时、回退原因；用于复现，不自动塞回 prompt。

### 4. 输出契约先于自由文本

第一版推荐响应：

```json
{
  "rewrites": [{"sourceIndex": 0, "text": "..."}],
  "actions": [],
  "confidence": 0.0
}
```

插件必须验证：数组长度不变、索引全覆盖且不重复、富文本标签保留、专名/数值/承诺语义不新增、长度上限合规。未来动作也只能是小型 enum 白名单，并再次用当前游戏状态校验目标；借鉴 Mantella 的动态 tool filtering，但不要复用其 Skyrim 动作 JSON。[5]

### 5. 故障模型按“对游戏零伤害”设计

- 单请求硬超时；取消过时响应；最多一次短重试。
- 解析/语义守卫失败：**显示原文、actions 置空**。
- 连续失败：熔断一段时间，期间完全旁路 LLM。
- TTS：异步、可取消、永不阻塞文字；云 TTS 失败可退系统语音或静音。
- sidecar 崩溃：看门狗有限次重启并恢复必要状态；采用 Mindcraft 的“过快崩溃停止重启”防 crash loop。[13][14]

## 可合法复用与不可直接照搬

### 优先复用/改写

1. **LLMUnity（Apache-2.0）**：`LLMAgent/LLMClient` 的 C# 客户端、历史持久化、overflow、取消与远程重试。分发时保留许可证/版权/NOTICE 要求，并逐项核对其原生依赖和模型许可证。[17][18][19]
2. **Mindcraft（MIT）**：History、ActionManager、AgentProcess 的设计或代码片段；保留版权和许可声明。[9][11][12]
3. **Interactive NPCs（MIT）**：仅可挑选独立的角色资料/历史组织思路；不要整体引入庞大的 CV/SadTalker notebook 栈。[23][24][25]
4. **Mantella**：若整个相关组件愿意按 AGPL-3.0 合规开源，可依法使用；否则只学习不受版权保护的架构思想并 clean-room 实现，避免复制其源码、动作 JSON、prompt 文本和角色数据。[2][5]

### 不可直接照搬

- Mantella 的 Skyrim/Fallout actor 字段、Papyrus/HTTP 协议、动作名、角色资料和 TTS 声线映射。
- Mindcraft 的 Mineflayer world API、`!command` 语法和 LLM 动态写/执行代码；其 README 自身也警告 prompt injection/RCE 风险。[8]
- LLMUnity 作为 Unity Package 直接塞进 FM26：FM26 是已编译 IL2CPP 游戏，不是可打开的 Unity 工程；本地 llama.cpp 原生库、GPU 占用和 interop 兼容性必须单独验证。[16][27]
- Interactive NPCs 的屏幕人脸识别与像素覆盖主路径：UI 变化、分辨率、多语言和窗口遮挡都会使上下文不可靠。[22]
- 任意项目中“LLM 输出字符串后立即执行动作”的示例；FM26 必须 schema 验证、状态复核、权限白名单，首版最好完全不执行游戏动作。

## 最终排序

1. **Mantella：最佳完整产品架构参考，但不是最佳直接代码来源（AGPL）。**
2. **LLMUnity：最佳 FM26 C#/Unity 许可友好代码来源，但只是通用底座。**
3. **Mindcraft：最佳记忆、动作韧性和进程监督参考；技术栈不匹配。**
4. **Interactive LLM Powered NPCs：验证“外挂式跨游戏交互”可行，但低活跃、弱故障治理，只作反例与视觉兜底参考。**

## Sources

[1] https://github.com/art-from-the-machine/Mantella — Mantella repository
[2] https://github.com/art-from-the-machine/Mantella/blob/main/LICENSE — Mantella AGPL-3.0 License
[3] https://github.com/art-from-the-machine/Mantella/blob/main/src/conversation/context.py — Mantella context.py
[4] https://github.com/art-from-the-machine/Mantella/blob/main/src/conversation/conversation_log.py — Mantella conversation_log.py
[5] https://github.com/art-from-the-machine/Mantella/blob/main/src/actions/function_manager.py — Mantella function_manager.py
[6] https://github.com/art-from-the-machine/Mantella/blob/main/src/output_manager.py — Mantella output_manager.py
[7] https://github.com/art-from-the-machine/Mantella/commit/c0c1ae6db01f3c2a14dbab8ec5c3e6419e4f6bac — Mantella latest inspected commit
[8] https://github.com/mindcraft-bots/mindcraft — Mindcraft repository
[9] https://github.com/mindcraft-bots/mindcraft/blob/develop/LICENSE — Mindcraft MIT License
[10] https://github.com/mindcraft-bots/mindcraft/blob/develop/src/models/prompter.js — Mindcraft prompter.js
[11] https://github.com/mindcraft-bots/mindcraft/blob/develop/src/agent/history.js — Mindcraft history.js
[12] https://github.com/mindcraft-bots/mindcraft/blob/develop/src/agent/action_manager.js — Mindcraft action_manager.js
[13] https://github.com/mindcraft-bots/mindcraft/blob/develop/src/process/agent_process.js — Mindcraft process supervisor
[14] https://github.com/mindcraft-bots/mindcraft/blob/develop/src/agent/speak.js — Mindcraft TTS queue
[15] https://github.com/mindcraft-bots/mindcraft/commit/5f3acc87b479864124173de444f31fa5538f94a6 — Mindcraft latest inspected commit
[16] https://github.com/undreamai/LLMUnity — LLMUnity repository
[17] https://github.com/undreamai/LLMUnity/blob/main/LICENSE.md — LLMUnity Apache-2.0 License
[18] https://github.com/undreamai/LLMUnity/blob/main/Runtime/LLMAgent.cs — LLMUnity LLMAgent.cs
[19] https://github.com/undreamai/LLMUnity/blob/main/Runtime/LLMClient.cs — LLMUnity LLMClient.cs
[20] https://github.com/undreamai/LLMUnity/blob/main/Samples~/FunctionCalling/FunctionCalling.cs — LLMUnity function calling sample
[21] https://github.com/undreamai/LLMUnity/commit/2c30b44020c7899153bbca02ec0faae73916c6ec — LLMUnity latest inspected commit
[22] https://github.com/AkshitIreddy/Interactive-LLM-Powered-NPCs — Interactive LLM Powered NPCs repository
[23] https://github.com/AkshitIreddy/Interactive-LLM-Powered-NPCs/blob/main/LICENSE — Interactive NPCs MIT License
[24] https://github.com/AkshitIreddy/Interactive-LLM-Powered-NPCs/blob/main/functions/conversation_loader.py — Interactive NPC conversation loader
[25] https://github.com/AkshitIreddy/Interactive-LLM-Powered-NPCs/blob/main/functions/audio_generate_side_character.py — Interactive NPC generation pipeline
[26] https://github.com/AkshitIreddy/Interactive-LLM-Powered-NPCs/commit/503ef3b64a921b6a11efa9e3e0432a0c3de3b619 — Interactive NPCs latest inspected commit
[27] https://github.com/GreenBeanGravy/FM26Access — FM26Access repository
