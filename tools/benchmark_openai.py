#!/usr/bin/env python
"""One sanitized OpenAI-compatible latency probe."""
from __future__ import annotations

import json
import os
import time
import urllib.request
from pathlib import Path


def load_dotenv(path: Path) -> None:
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


def main() -> int:
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    base = os.environ.get("FM26_AI_BASE_URL", "").rstrip("/")
    key = os.environ.get("FM26_AI_API_KEY", "")
    model = os.environ.get("FM26_AI_MODEL", "")
    timeout = float(os.environ.get("FM26_AI_TIMEOUT", "30"))
    if not base or not key or not model or key == "replace-me":
        raise SystemExit("Configure FM26_AI_BASE_URL, FM26_AI_API_KEY and FM26_AI_MODEL in .env")
    endpoint = base if base.endswith("/chat/completions") else base + "/chat/completions"
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": "Rewrite FM dialogue in natural Simplified Chinese. Preserve intent. Output one sentence only."},
            {"role": "user", "content": "I am pleased with the team's performance."},
        ],
        "temperature": 0.2,
        "max_tokens": 80,
        "stream": False,
    }
    request = urllib.request.Request(
        endpoint,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
    )
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data = json.loads(response.read().decode("utf-8"))
        text = data["choices"][0]["message"].get("content", "")
        result = {"ok": True, "status": response.status, "latency_seconds": round(time.perf_counter() - started, 3), "model": data.get("model", model), "output_chars": len(text), "content": text}
    except Exception as exc:
        result = {"ok": False, "latency_seconds": round(time.perf_counter() - started, 3), "error": f"{type(exc).__name__}: {exc}"}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
