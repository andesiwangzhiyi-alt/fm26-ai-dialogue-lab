// P3：只读 UI 探针。
// 目标（均只读、不修改 UI）：
//  1) 枚举当前所有 UIDocument 的 rootVisualElement 与 TextElement 数量；
//  2) 通过 Harmony Postfix 观察 PanelManager.OnPanelLoadedInternal（若类型在 interop 中存在）；
//  3) 输出到 BepInEx 日志，供里程碑审查。
using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using BepInEx.Logging;
using HarmonyLib;
using Il2CppInterop.Runtime;
using UnityEngine;
using UnityEngine.UIElements;

namespace FMDialogueAILab
{
    public sealed class UiProbe : IDisposable
    {
        private static readonly HashSet<string> LoggedPanels = new();
        private Harmony? _harmony;
        private int _dumped;

        public void Start(ManualLogSource log)
        {
            try
            {
                _harmony = new Harmony(PluginInfo.GUID + ".probe");
                int patched = TryPatchPanelManager(_harmony);
                log.LogInfo($"[UiProbe] Harmony patches applied: {patched}");
            }
            catch (Exception ex)
            {
                log.LogWarning($"[UiProbe] harmony setup failed (fail-open): {ex.Message}");
            }
        }

        public void DumpOnce(ManualLogSource log)
        {
            if (_dumped++ > 0) return;
            try
            {
                var docs = UnityEngine.Object.FindObjectsOfType<UIDocument>();
                log.LogInfo($"[UiProbe] UIDocument count = {docs.Length}");
                foreach (var doc in docs.Take(10))
                {
                    try
                    {
                        if (doc == null || doc.rootVisualElement == null) continue;
                        int text = CountTextElements(doc.rootVisualElement);
                        string name = doc.name ?? "(unnamed)";
                        log.LogInfo($"[UiProbe]   doc '{name}' root='{doc.rootVisualElement.name}' textElements={text} children={doc.rootVisualElement.childCount}");
                    }
                    catch (Exception e)
                    {
                        log.LogWarning($"[UiProbe]   doc scan skipped: {e.Message}");
                    }
                }
            }
            catch (Exception ex)
            {
                log.LogWarning($"[UiProbe] UIDocument enumeration failed (fail-open): {ex.Message}");
            }
        }

        private static int CountTextElements(VisualElement root)
        {
            int n = 0;
            var stack = new Stack<VisualElement>();
            stack.Push(root);
            while (stack.Count > 0)
            {
                var ve = stack.Pop();
                if (ve == null) continue;
                try { if (ve is TextElement) n++; } catch { }
                for (int i = 0; i < ve.childCount; i++)
                {
                    try { var c = ve.ElementAt(i); if (c != null) stack.Push(c); } catch { }
                }
            }
            return n;
        }

        // 用反射定位 FM.UI.PanelManager.OnPanelLoadedInternal，避免强类型依赖；找不到就跳过。
        private int TryPatchPanelManager(Harmony harmony)
        {
            int count = 0;
            try
            {
                var t = Il2CppType.From(typeof(UnityEngine.Object));
                foreach (var asm in AppDomain.CurrentDomain.GetAssemblies())
                {
                    if (!asm.FullName.Contains("FM.UI")) continue;
                    foreach (var type in SafeTypes(asm))
                    {
                        if (type == null || !type.Name.Contains("PanelManager")) continue;
                        var m = type.GetMethod("OnPanelLoadedInternal", BindingFlags.Instance | BindingFlags.NonPublic | BindingFlags.Public);
                        if (m == null) continue;
                        harmony.Patch(m, postfix: new HarmonyMethod(typeof(UiProbe).GetMethod(nameof(OnPanelLoadedPostfix), BindingFlags.Static | BindingFlags.Public)));
                        Plugin.Logger?.LogInfo($"[UiProbe] patched {type.FullName}.OnPanelLoadedInternal");
                        count++;
                    }
                }
            }
            catch (Exception ex)
            {
                Plugin.Logger?.LogWarning($"[UiProbe] PanelManager patch skipped (fail-open): {ex.Message}");
            }
            return count;
        }

        public static void OnPanelLoadedPostfix(object __instance, object panel)
        {
            try
            {
                var log = Plugin.Logger;
                if (log == null) return;
                string label = panel?.ToString() ?? "(null panel)";
                if (LoggedPanels.Add(label) && LoggedPanels.Count <= 40)
                {
                    log.LogInfo($"[UiProbe] PanelLoaded: {label}");
                }
            }
            catch { /* never let a probe break the game */ }
        }

        public void Dispose()
        {
            try { _harmony?.UnpatchSelf(); } catch { }
        }

        private static Type[] SafeTypes(Assembly asm)
        {
            try { return asm.GetTypes(); }
            catch (ReflectionTypeLoadException ex) { return ex.Types.Where(t => t != null).ToArray()!; }
        }
    }
}
