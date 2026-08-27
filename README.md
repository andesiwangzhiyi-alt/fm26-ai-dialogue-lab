# FM26 AI Dialogue Lab

Football Manager 26 AI 对话模组的独立研究与开发迭代仓库。

## 当前状态

- 已验证 FM26 26.3.2 + BepInEx 6 IL2CPP be.755 可加载 AI Dialogue；
- 已验证社区简体中文补丁可工作；
- OpenAI-compatible API 已连通，但实时生成存在长尾延迟；
- 本机模组当前默认**停用**，完整 payload 保存在独立本地 Kit；
- 下一阶段重点：低延迟、超时回退、缓存、语义约束与 clean-room 自研。

## 仓库边界

本仓库只保存我们自己的脚本、测试和文档，不分发：

- BepInEx 或第三方 AI Dialogue DLL/压缩包；
- 反编译得到的第三方源码；
- 游戏文件、运行时缓存、interop 目录；
- API key、真实配置和接口响应。

现有 AIDialogue 为闭源第三方作品。后续实现必须基于公开 API/行为测试进行 clean-room 开发，不能直接复制反编译代码。

## 本机快速启用/停用

本机恢复包位于：

`C:\Users\25671\FM26-AI-Dialogue-Kit`

详细手动移动方式见 [docs/manual-enable-disable.md](docs/manual-enable-disable.md)。

## 工具

```bash
# 检查/移动本地 payload（示例）
python tools/mod_manager.py status --kit "C:/path/to/FM26-AI-Dialogue-Kit" --game "C:/path/to/Football Manager 26"
python tools/mod_manager.py enable --kit "C:/path/to/FM26-AI-Dialogue-Kit" --game "C:/path/to/Football Manager 26"
python tools/mod_manager.py disable --kit "C:/path/to/FM26-AI-Dialogue-Kit" --game "C:/path/to/Football Manager 26"

# API 延迟测试
copy .env.example .env
python tools/benchmark_openai.py

# 测试
python -m unittest discover -s tests -v
```

## 文档

- [docs/research-summary-2026-08-27.md](docs/research-summary-2026-08-27.md) — 源码可得性、同类项目、FM26 接口与合规边界调研
- [docs/interfaces.md](docs/interfaces.md) — clean-room 接口事实与待验证项
- [docs/roadmap.md](docs/roadmap.md) — 稳步推进路线图（L0→P9）
- [docs/sources-ledger.json](docs/sources-ledger.json) — 调研证据清单
- [docs/manual-enable-disable.md](docs/manual-enable-disable.md) — 本机 Kit 手动启停

## 路线图

见 [docs/roadmap.md](docs/roadmap.md)。当前进展：L0 已完成；下一步是 P1 本机 BepInEx 构建环境。

## 许可

仓库内原创代码和文档使用 MIT License；第三方组件遵循各自许可，本仓库不授予其再分发权。
