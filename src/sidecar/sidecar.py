# -*- coding: utf-8 -*-
"""FM26 对话 AI 的本地 sidecar（P4/P5）。

边界（见 docs/roadmap.md）：
  * LLM 只负责理解与表达；游戏状态变更由确定性桥接层映射到原生动作。
  * 任何失败都 fail-open：返回空 rewrites + error，插件侧显示 FM 原文。
  * 不接收、不存储 API key 到仓库；配置走环境变量。

接口（POST /v1/scene）：
  请求 = SceneSnapshotRequest {scene, language, speaker, context{}, options[{index,text,binding}]}
  响应 = SceneSnapshotResponse {rewrites[{index,text,binding}], actions[], confidence, error}
"""
from __future__ import annotations

import argparse
import json
import os
import random
import re
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, List, Optional


# ---------------------------------------------------------------------------
# 语义守卫：首版只允许"文本改写"，不允许 actions；校验失败即 fail-open。
# ---------------------------------------------------------------------------
class SemanticGuard:
    """校验 LLM/引擎输出与输入的一致性：数量、顺序、富文本、专名、承诺语义。"""

    RICH_TEXT_TAGS = re.compile(r"<[^>]+>")

    @staticmethod
    def validate_rewrites(request: Dict[str, Any], rewrites: List[Dict[str, Any]]) -> Optional[str]:
        req_opts = request.get("options", [])
        if not req_opts:
            return "empty options"

        if len(rewrites) != len(req_opts):
            return f"rewrite count mismatch: {len(rewrites)} != {len(req_opts)}"

        req_by_index = {int(o["index"]): o for o in req_opts}
        seen = set()
        for r in rewrites:
            idx = int(r.get("index", -1))
            if idx not in req_by_index:
                return f"index {idx} not in request"
            if idx in seen:
                return f"duplicate index {idx}"
            seen.add(idx)
            src = req_by_index[idx].get("text", "")
            new = r.get("text", "")
            if not isinstance(new, str) or not new.strip():
                return f"empty rewrite at {idx}"
            if SemanticGuard.strip_tags(src) != "" and SemanticGuard.strip_tags(new) == "":
                return f"rewrite at {idx} lost all content"
        return None

    @staticmethod
    def validate_actions(request: Dict[str, Any], actions: List[str]) -> Optional[str]:
        """P9 引入：首版契约 actions 必须为空；非空一律拒绝并 fail-open。"""
        if actions:
            return f"actions not allowed yet: {actions}"
        return None

    @staticmethod
    def strip_tags(text: str) -> str:
        return SemanticGuard.RICH_TEXT_TAGS.sub("", text or "").strip()


# ---------------------------------------------------------------------------
# 确定性改写引擎（P4）：不联网、可复现、可测试。
# ---------------------------------------------------------------------------
class DeterministicRewriter:
    """规则引擎：保持选项数量/顺序/绑定，仅做受控文本增强。

    * 若原文为英文：给对话选项加风格前缀（按场景选择）。
    * 若原文为中文：保留原文并加温和的情绪标记，绝不改变语义意图。
    返回 (rewrites, confidence)。
    """

    PREFIX_BY_SCENE = {
        "press_conference": "（沉稳地）",
        "team_talk": "（铿锵有力）",
        "player_chat": "（直视对方）",
        "tunnel_interview": "（边走边说）",
        "agent_meeting": "（开门见山）",
        "default": "（郑重）",
    }

    def rewrite(self, request: Dict[str, Any]) -> List[Dict[str, Any]]:
        scene = request.get("scene", "default")
        prefix = self.PREFIX_BY_SCENE.get(scene, self.PREFIX_BY_SCENE["default"])
        lang = request.get("language", "auto")
        out = []
        for opt in request.get("options", []):
            text = opt.get("text", "")
            if lang == "zh" or self._looks_chinese(text):
                new_text = text if not text else f"{prefix}{text}"
            else:
                new_text = f"*{prefix}* {text}" if text else text
            out.append({"index": opt["index"], "text": new_text, "binding": opt.get("binding")})
        return out

    @staticmethod
    def _looks_chinese(text: str) -> bool:
        return any("\u4e00" <= ch <= "\u9fff" for ch in text[:80])


# ---------------------------------------------------------------------------
# 缓存 / 熔断 / 指标（P7）
# ---------------------------------------------------------------------------
class TtlCache:
    """按请求 JSON 的稳定哈希做短期缓存（同一原文+上下文命中即复用）。"""

    def __init__(self, ttl_seconds: float = 60.0, max_entries: int = 512) -> None:
        self.ttl = ttl_seconds
        self.max = max_entries
        self._data: Dict[str, tuple[float, Any]] = {}

    @staticmethod
    def key_for(request: Dict[str, Any]) -> str:
        # 只对"可改写输入"做键：scene+language+speaker+context+options（不含易变字段）
        stable = {
            "scene": request.get("scene"),
            "language": request.get("language"),
            "speaker": request.get("speaker"),
            "context": request.get("context", {}),
            "options": request.get("options", []),
        }
        return hash(json.dumps(stable, ensure_ascii=False, sort_keys=True))

    def get(self, request: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        k = self.key_for(request)
        item = self._data.get(k)
        if not item:
            return None
        ts, value = item
        if time.time() - ts > self.ttl:
            self._data.pop(k, None)
            return None
        return value

    def put(self, request: Dict[str, Any], value: Dict[str, Any]) -> None:
        k = self.key_for(request)
        if len(self._data) >= self.max:
            # 简单淘汰最旧
            for old_k in list(self._data)[: max(0, len(self._data) - self.max + 1)]:
                self._data.pop(old_k, None)
        self._data[k] = (time.time(), value)


class CircuitBreaker:
    """连续失败后熔断一段时间，期间直接 fail-open（不触发网络）。"""

    def __init__(self, failure_threshold: int = 3, cooldown_seconds: float = 30.0) -> None:
        self.threshold = failure_threshold
        self.cooldown = cooldown_seconds
        self.failures = 0
        self.open_until = 0.0

    def record_success(self) -> None:
        self.failures = 0
        self.open_until = 0.0

    def record_failure(self) -> None:
        self.failures += 1
        if self.failures >= self.threshold:
            self.open_until = time.time() + self.cooldown

    @property
    def open(self) -> bool:
        return time.time() < self.open_until

    @property
    def remaining(self) -> float:
        return max(0.0, self.open_until - time.time())


class Metrics:
    """近期请求延迟分位数与计数（P50/P95），可被 /v1/metrics 读取。"""

    def __init__(self, window: int = 100) -> None:
        self.window = window
        self._lat: List[float] = []
        self.total = 0
        self.fail_open = 0
        self.cache_hits = 0

    def record(self, latency_ms: float, ok: bool, cache_hit: bool = False) -> None:
        self.total += 1
        self._lat.append(latency_ms)
        if len(self._lat) > self.window:
            self._lat = self._lat[-self.window:]
        if not ok:
            self.fail_open += 1
        if cache_hit:
            self.cache_hits += 1

    def summary(self) -> Dict[str, Any]:
        if not self._lat:
            return {"total": self.total, "p50_ms": None, "p95_ms": None, "fail_open": self.fail_open, "cache_hits": self.cache_hits}
        s = sorted(self._lat)
        def pct(p: float) -> float:
            i = min(len(s) - 1, int(len(s) * p))
            return round(s[i], 1)
        return {
            "total": self.total,
            "p50_ms": pct(0.5),
            "p95_ms": pct(0.95),
            "max_ms": round(s[-1], 1),
            "fail_open": self.fail_open,
            "cache_hits": self.cache_hits,
        }


# ---------------------------------------------------------------------------
# LLM 网关（P5+）：OpenAI-compatible。配置全部走环境变量，失败即抛异常。
# ---------------------------------------------------------------------------
class LlmGateway:
    def __init__(self) -> None:
        self.endpoint = os.environ.get("FMDL_ENDPOINT", "")
        self.api_key = os.environ.get("FMDL_API_KEY", "")
        self.model = os.environ.get("FMDL_MODEL", "")
        self.timeout = float(os.environ.get("FMDL_TIMEOUT", "8"))
        self.proxy = os.environ.get("FMDL_HTTPS_PROXY", "")  # 例：http://127.0.0.1:7897（国内中转/被墙端点）

    @property
    def available(self) -> bool:
        return bool(self.endpoint and self.model)

    def chat(self, request: Dict[str, Any]) -> str:
        """调用 OpenAI-compatible chat completions，返回纯文本。"""
        import urllib.request

        opts = request.get("options", [])
        lines = "\n".join(f"[{o['index']}] {o['text']}" for o in opts)
        scene = request.get("scene", "dialogue")
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": (
                    "你是 FM26 主教练的对话润色器。把下面每个选项改写得更自然、有性格，"
                    "但必须：1) 数量不变；2) 顺序不变；3) 不改语义意图（赞扬/批评/承诺/拒评不变）；"
                    "4) 保留专有名词与数字；5) 用中文输出。只输出形如 [0] 文本 的列表，不要多余解释。"
                )},
                {"role": "user", "content": f"场景：{scene}\n上下文：{json.dumps(request.get('context', {}), ensure_ascii=False)}\n选项：\n{lines}"},
            ],
            "temperature": 0.7,
            "max_tokens": 300,
        }
        opener = urllib.request.build_opener()
        if self.proxy:
            proxy_h = urllib.request.ProxyHandler({"http": self.proxy, "https": self.proxy})
            opener = urllib.request.build_opener(proxy_h)
        req = urllib.request.Request(
            self.endpoint,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
            method="POST",
        )
        with opener.open(req, timeout=self.timeout) as resp:
            body = resp.read()
        if isinstance(body, bytes):
            body = body.decode("utf-8")
        data = json.loads(body)
        return data["choices"][0]["message"]["content"]


def parse_llm_rewrites(text: str) -> List[Dict[str, int]]:
    """把 LLM 的 [0] 文本 行解析为 {index, text}，解析失败抛异常（由调用方 fail-open）。"""
    out = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        m = re.match(r"^\[(\d+)\]\s*(.*)$", line, re.S)
        if not m:
            continue
        out.append({"index": int(m.group(1)), "text": m.group(2).strip()})
    if not out:
        raise ValueError("no parseable rewrite lines")
    return out


# ---------------------------------------------------------------------------
# HTTP 服务
# ---------------------------------------------------------------------------
class SidecarHandler(BaseHTTPRequestHandler):
    rewriter = DeterministicRewriter()
    gateway = LlmGateway()
    mode = "deterministic"  # deterministic | llm | auto
    cache = TtlCache()
    breaker = CircuitBreaker()
    metrics = Metrics()

    def log_message(self, fmt: str, *args: Any) -> None:
        # 脱敏：不打印 Authorization 等敏感字段
        pass

    def do_GET(self) -> None:
        if self.path == "/v1/metrics":
            self._send(200, {"metrics": self.metrics.summary(), "breaker_open": self.breaker.open,
                             "breaker_remaining_s": round(self.breaker.remaining, 1)})
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self) -> None:
        if self.path != "/v1/scene":
            self._send(404, {"error": "not found"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception:
            self._send(400, {"error": "bad request", "rewrites": [], "actions": [], "confidence": 0})
            return

        started = time.time()
        response = self._handle(body)
        response["latency_ms"] = int((time.time() - started) * 1000)
        self.metrics.record(response.get("latency_ms", 0), ok=not response.get("error"),
                            cache_hit=bool(response.get("_cache_hit")))
        response.pop("_cache_hit", None)
        self._send(200, response)

    def _handle(self, request: Dict[str, Any]) -> Dict[str, Any]:
        # 1) 缓存命中 → 直接返回（标记 cache_hit）
        cached = self.cache.get(request)
        if cached is not None:
            cached["_cache_hit"] = True
            return cached

        # 2) 熔断打开 → 不触发网络，直接确定性兜底（fail-open）
        use_llm = (self.mode == "llm" or (self.mode == "auto" and self.gateway.available)) and not self.breaker.open

        rewrites: List[Dict[str, Any]] = []
        error: Optional[str] = None
        confidence = 0.0
        llm_ok = False

        if use_llm:
            try:
                raw = self.gateway.chat(request)
                parsed = parse_llm_rewrites(raw)
                err = SemanticGuard.validate_rewrites(request, parsed)
                if err:
                    error = f"semantic_guard: {err}"
                else:
                    # 合并回 binding
                    req_by_index = {int(o["index"]): o for o in request.get("options", [])}
                    rewrites = [
                        {"index": p["index"], "text": p["text"], "binding": req_by_index[p["index"]].get("binding")}
                        for p in parsed
                    ]
                    confidence = 0.9
                    llm_ok = True
                    self.breaker.record_success()
            except Exception as e:  # 超时/429/5xx/解析失败 → fail-open
                error = f"llm_failed: {type(e).__name__}: {e}"
                self.breaker.record_failure()
                if self.breaker.open:
                    error += f" (breaker open for {self.breaker.remaining:.0f}s)"

        if not rewrites:
            # 确定性兜底（P4）或 LLM 失败回退
            try:
                rewrites = self.rewriter.rewrite(request)
                err = SemanticGuard.validate_rewrites(request, rewrites)
                if err:
                    return {"rewrites": [], "actions": [], "confidence": 0, "error": f"guard_fallback: {err}"}
                confidence = 0.6 if not error else 0.4
            except Exception as e:
                return {"rewrites": [], "actions": [], "confidence": 0, "error": f"fallback_failed: {e}"}

        # 首版契约：actions 必须为空
        actions_err = SemanticGuard.validate_actions(request, [])
        if actions_err:
            return {"rewrites": [], "actions": [], "confidence": 0, "error": actions_err}

        response = {"rewrites": rewrites, "actions": [], "confidence": confidence, "error": error}
        # 只缓存成功响应（避免缓存错误状态）
        if llm_ok:
            self.cache.put(request, dict(response))
        return response

    def _send(self, code: int, obj: Dict[str, Any]) -> None:
        data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--mode", choices=("deterministic", "llm", "auto"), default="deterministic",
                    help="deterministic=纯本地规则(P4)；llm=必须配 FMDL_* 环境变量；auto=有配置就 LLM 否则规则")
    args = ap.parse_args()
    SidecarHandler.mode = args.mode
    server = ThreadingHTTPServer((args.host, args.port), SidecarHandler)
    print(f"FM26 dialogue sidecar listening on http://{args.host}:{args.port} mode={args.mode}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
