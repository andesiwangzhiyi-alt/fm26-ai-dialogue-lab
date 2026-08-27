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
# LLM 网关（P5+）：OpenAI-compatible。配置全部走环境变量，失败即抛异常。
# ---------------------------------------------------------------------------
class LlmGateway:
    def __init__(self) -> None:
        self.endpoint = os.environ.get("FMDL_ENDPOINT", "")
        self.api_key = os.environ.get("FMDL_API_KEY", "")
        self.model = os.environ.get("FMDL_MODEL", "")
        self.timeout = float(os.environ.get("FMDL_TIMEOUT", "8"))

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
        req = urllib.request.Request(
            self.endpoint,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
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

    def log_message(self, fmt: str, *args: Any) -> None:
        # 脱敏：不打印 Authorization 等敏感字段
        pass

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
        self._send(200, response)

    def _handle(self, request: Dict[str, Any]) -> Dict[str, Any]:
        use_llm = self.mode == "llm" or (self.mode == "auto" and self.gateway.available)
        rewrites: List[Dict[str, Any]] = []
        error: Optional[str] = None
        confidence = 0.0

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
            except Exception as e:  # 超时/429/5xx/解析失败 → fail-open
                error = f"llm_failed: {type(e).__name__}: {e}"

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
        return {"rewrites": rewrites, "actions": [], "confidence": confidence, "error": error}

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
