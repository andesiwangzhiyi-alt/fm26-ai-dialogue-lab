// P2 + P3 + P4 入口：最小可加载插件。
// 配置开关：
//   [General] UiProbeEnabled = true   -> 只读 UI 探针（P3）
//   [General] DeterministicRewrite = true -> 本地确定性改写（P4，不联网、不改绑定）
using BepInEx;
using BepInEx.Configuration;
using BepInEx.Logging;
using BepInEx.Unity.IL2CPP;

namespace FMDialogueAILab
{
    [BepInPlugin(PluginInfo.GUID, PluginInfo.NAME, PluginInfo.VERSION)]
    public class Plugin : BasePlugin
    {
        public static ManualLogSource? Logger;
        public static ConfigEntry<bool>? UiProbeEnabled;
        public static ConfigEntry<bool>? DeterministicRewrite;

        private UiProbe? _probe;
        private ProbeBehaviour? _behaviour;

        public override void Load()
        {
            Logger = Log;
            Log.LogInfo($"[{PluginInfo.NAME}] v{PluginInfo.VERSION} loading (clean-room)");

            UiProbeEnabled = Config.Bind("General", "UiProbeEnabled", true, "启用只读 UI 探针（P3，仅日志）");
            DeterministicRewrite = Config.Bind("General", "DeterministicRewrite", false, "启用本地确定性改写（P4，不联网）");

            if (UiProbeEnabled.Value)
            {
                _probe = new UiProbe();
                _probe.Start(Log);
                _behaviour = CreateProbeBehaviour();
                Log.LogInfo("[Plugin] UI probe armed");
            }
            else
            {
                Log.LogInfo("[Plugin] UI probe disabled");
            }
            Log.LogInfo($"[{PluginInfo.NAME}] v{PluginInfo.VERSION} loaded");
        }

        public override bool Unload()
        {
            try { _probe?.Dispose(); } catch { }
            try { if (_behaviour != null) UnityEngine.Object.Destroy(_behaviour); } catch { }
            return base.Unload();
        }

        private ProbeBehaviour CreateProbeBehaviour()
        {
            var go = new UnityEngine.GameObject("FMDialogueAILab_Probe");
            UnityEngine.Object.DontDestroyOnLoad(go);
            var behaviour = go.AddComponent<ProbeBehaviour>();
            behaviour.Probe = _probe;
            return behaviour;
        }
    }

    public sealed class ProbeBehaviour : UnityEngine.MonoBehaviour
    {
        public UiProbe? Probe;
        private float _timer;
        private bool _dumped;

        private void Update()
        {
            _timer += UnityEngine.Time.deltaTime;
            if (_timer < 3f) return;
            _timer = 0f;
            if (!_dumped)
            {
                _dumped = true;
                try { Probe?.DumpOnce(Plugin.Logger!); } catch { }
            }
            // P4 本地改写轮询可在此挂载（后续里程碑）
        }
    }

    public static class PluginInfo
    {
        public const string GUID = "lab.fmdialogueai.cleanroom";
        public const string NAME = "FM Dialogue AI Lab";
        public const string VERSION = "0.3.0";
    }
}
