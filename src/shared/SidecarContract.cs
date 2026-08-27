// 共享 JSON 契约：插件(FM26 内) <-> sidecar(本机 localhost HTTP)。
// 首版只允许 rewrites（文本改写），actions 恒为空数组；任何失败插件必须显示原文。
using System.Collections.Generic;
using System.Text.Json.Serialization;

namespace FMDialogueAILab.Contract
{
    public sealed class DialogueOption
    {
        [JsonPropertyName("index")] public int Index { get; set; }
        [JsonPropertyName("text")] public string Text { get; set; } = "";
        // 稳定绑定键：插件用它保证改写后仍点回 FM 原按钮（不改变绑定）。
        [JsonPropertyName("binding")] public string? Binding { get; set; }
    }

    public sealed class SceneSnapshotRequest
    {
        [JsonPropertyName("scene")] public string Scene { get; set; } = "unknown";
        [JsonPropertyName("language")] public string Language { get; set; } = "auto";
        [JsonPropertyName("speaker")] public string? Speaker { get; set; }
        [JsonPropertyName("context")] public Dictionary<string, string> Context { get; set; } = new();
        [JsonPropertyName("options")] public List<DialogueOption> Options { get; set; } = new();
    }

    public sealed class SceneSnapshotResponse
    {
        [JsonPropertyName("rewrites")] public List<DialogueOption> Rewrites { get; set; } = new();
        [JsonPropertyName("actions")] public List<string> Actions { get; set; } = new(); // 首版恒空
        [JsonPropertyName("confidence")] public double Confidence { get; set; }
        [JsonPropertyName("error")] public string? Error { get; set; }
    }
}
