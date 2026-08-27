# 手动启用与停用

> 操作前必须保存并退出 FM26。

本机游戏目录：

`C:\Program Files (x86)\Steam\steamapps\common\Football Manager 26`

本机离线 Kit：

`C:\Users\25671\FM26-AI-Dialogue-Kit`

## 启用

进入 Kit 的 `payload` 文件夹，把以下六项整体**剪切**到 FM26 根目录（与 `fm.exe` 同级）：

1. `BepInEx` 文件夹
2. `dotnet` 文件夹
3. `changelog.txt`
4. `doorstop_config.ini`
5. `winhttp.dll`
6. `.doorstop_version`

这六项缺一不可。不要只复制 `AIDialogue.dll`。

## 停用

把上述六项从 FM26 根目录整体剪切回 Kit 的 `payload`。停用后游戏目录不应存在这六项，BepInEx 不会注入 FM26。

## 一键方式

本机 Kit 已附带：

- `启用模组.cmd`
- `停用模组.cmd`
- `toggle_mod.py`

脚本会在 FM26 正在运行、文件缺失或目标冲突时拒绝操作。遇到 Program Files 权限不足时，右键 `.cmd` 选择“以管理员身份运行”。

## 安全提示

`payload/BepInEx/config/AIDialogue.cfg` 可能含 API key，只能本地保存，不得提交到本仓库或公开分享。
