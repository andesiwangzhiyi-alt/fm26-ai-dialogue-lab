# 开发路线图

> 2026-08-27 更新：补充基于全网调研的稳步推进阶段划分与出口判据。完整调研见
> [research-summary-2026-08-27.md](research-summary-2026-08-27.md)、接口事实见 [interfaces.md](interfaces.md)、证据清单见 [sources-ledger.json](sources-ledger.json)。

**架构边界（贯穿始终）**：LLM 只负责理解和表达；游戏状态变更必须由受约束、可验证的确定性桥接层映射到 FM 原生动作。任何解析/网络/Hook 异常都 fail-open 回 FM 原文，模组永远不是正常游玩硬依赖。

**阶段符号**：P = 需要本机 FM26+BepInEx 环境才能验证的实验；L = 纯工程/文档。

## L0：工程与安全（已完成）

- [x] 完整 payload 可逆移入/移出游戏目录（Kit）
- [x] 冲突、缺文件、游戏运行中拒绝移动
- [x] 第三方二进制和密钥排除于 Git
- [ ] 对关键离线包做自动哈希复核
- [x] 脱敏 API 延迟探针（benchmark_openai.py）
- [ ] 统一延迟指标：首 token / P50 / P95 / 输出长度 / 错误率

## P1：本机构建环境（clean-room 起点）

- [ ] 在 `fm26-ai-dialogue-lab` 下建 BepInEx 6 IL2CPP 插件工程（.csproj）
- [ ] 引用本机生成的 `BepInEx/core` 与 `BepInEx/interop`；这些程序集进 `.gitignore`
- [ ] `dotnet build` 产出可分发 DLL（分发仅限 DLL 与源码，不含 interop）
- **出口判据**：构建成功且工作区无版权/二进制文件被 Git 跟踪。

## P2：最小可加载插件

- [ ] 空插件：`[BepInPlugin]` + `BasePlugin.Load()` 写日志
- [ ] 停用插件后 FM 可正常游玩
- **出口判据**：游戏内 `BepInEx/LogOutput.log` 出现我们的加载行；验证类型注册无异常。

## P3：只读 UI 探针（第一自研里程碑）

- [ ] 优先订阅生命周期事件识别场景（而非每帧遍历）：
  - `FM.UI.PanelManager.OnPanelLoadedInternal` / `PanelClosed`
  - `FM.UI.ContinueManagerModule.SetContinueState(ContinueFlowState)`（枚举含 PressConference/TeamTalk/FullTimeTeamTalk/TunnelInterview）
  - `FM.UI.FMDialogHandler.HandleTriggerDialogEvent` / `SI.Bindable.DialogManager.CloseCurrentDialogEvent`
- [ ] 用零依赖探针验证链路：Harmony postfix 打 `UnityEngine.UIElements.TextElement.set_text`（`ChangeEvent<string>`）
- [ ] 反射式扫描 proxy 程序集验证 `SIText.SetFinalText` 与 `FMNavigationManager.CurrentFocus`（存在与否给出确定结论）
- [ ] 记录进入/退出谈话、队会、发布会、训话、采访页面的事件；取数走 UI 树 + binding store（`BindingRoot_TeamTalkPanel`/`ActionTitle`）双路径
- [ ] 退出页面后不访问已销毁对象（空引用保护 + 日志）
- **出口判据**：进入各对话页面能打印页面类型与文本元素树；**不修改任何 UI**。

## P4：确定性本地改写（不联网）

- [ ] 纯本地规则替换选项文本（不改按钮 ID / 绑定）
- [ ] 点击替换后的选项，FM 原生效果不变
- [ ] 关闭插件即回原文
- **出口判据**：游戏内可见替换且行为一致；回归表记录。

## P5：异步 LLM 调用 + fail-open

- [ ] 接入 OpenAI-compatible API（复用 benchmark_openai.py 探针配置）
- [ ] 异步发起请求，不阻塞 UI 线程；先用 thinking 占位
- [ ] 超时 / 429 / 5xx / 非法 JSON / UI 已销毁 → 立即恢复原文
- [ ] 日志不泄漏 API key
- **出口判据**：断网、错误 key、超时三种故障注入下全部回退原文，游戏不卡死。

## P6：场景上下文与结构化输出

- [ ] 按场景注入可读上下文（赛果、士气、等级、关系等只读信息）
- [ ] 要求结构化 JSON，校验「选项数、顺序、语义意图」一致
- [ ] 校验失败回退原文；解析器单元测试覆盖
- [ ] 保留 HTML/富文本标签与按钮绑定
- **出口判据**：机制意图保持 100%（赞扬/批评/承诺/威胁/拒评等），标签保持 100%。

## P7：体验工程（解决低延迟）

- [ ] 流式显示：先原文，生成完成后无阻塞替换
- [ ] 同原文+关键上下文短期缓存
- [ ] 2–3 秒软超时，硬超时回原文；主接口失败熔断降级模板/缓存
- [ ] 记录首 token / 总耗时 / P50 / P95，模型路由与并发上限
- **出口判据**：典型短改写 P50 < 2.5s，P95 预算明确；与既有基线（gpt-5.4-mini ~1.5s / DeepSeek V4 Flash ~10.4s）量化对比。

## P8：中文场景回归与版本矩阵

- [ ] 简中界面 / 中英切换回归
- [ ] 核心场景回归清单（一对一/小组会/队会/发布会/隧道采访/训话）
- [ ] FM26 小版本更新后的接口漂移检查
- **出口判据**：回归清单全绿；记录每轮游戏版本与插件兼容矩阵。

## P9（可选）：自由输入对话

- [ ] LLM 只产生「受约束意图」（如：鼓励、警告、承诺、拒评）
- [ ] 确定性桥接层把意图映射到 FM 原生动作白名单
- [ ] 用户确认后才执行；全程不直接写士气/承诺/合同/存档
- [ ] 白名单外动作拒绝并回原文
- **出口判据**：未确认不改任何状态；白名单外动作 100% 拒绝。

## 验收门槛（总）

- 机制意图保持 100%；标签/格式保持 100%；API 失败原文回退 100%
- 日志不泄漏 API key；禁用插件游戏完全正常
- clean-room 无任何闭源 DLL 反编译代码进入仓库
