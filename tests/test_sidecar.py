# -*- coding: utf-8 -*-
"""P4/P5/P6 sidecar 单元测试：确定性改写、语义守卫、fail-open、LLM 解析。"""
import json
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src" / "sidecar"))

from sidecar import (
    DeterministicRewriter,
    LlmGateway,
    SemanticGuard,
    parse_llm_rewrites,
)

SAMPLE = {
    "scene": "press_conference",
    "language": "zh",
    "speaker": "manager",
    "context": {"result": "win"},
    "options": [
        {"index": 0, "text": "我们对胜利感到满意。", "binding": "btn0"},
        {"index": 1, "text": "下一场我们会更专注。", "binding": "btn1"},
    ],
}


class TestDeterministicRewriter(unittest.TestCase):
    def test_count_and_order_preserved(self):
        out = DeterministicRewriter().rewrite(SAMPLE)
        self.assertEqual(len(out), 2)
        self.assertEqual([o["index"] for o in out], [0, 1])
        self.assertEqual([o["binding"] for o in out], ["btn0", "btn1"])
        self.assertTrue(out[0]["text"].startswith("（"))

    def test_chinese_detection(self):
        self.assertTrue(DeterministicRewriter._looks_chinese("我们赢球了"))
        self.assertFalse(DeterministicRewriter._looks_chinese("We won"))

    def test_english_prefix(self):
        req = dict(SAMPLE, language="en", options=[{"index": 0, "text": "We are happy.", "binding": "b"}])
        out = DeterministicRewriter().rewrite(req)
        self.assertIn("*", out[0]["text"])


class TestSemanticGuard(unittest.TestCase):
    def test_ok_rewrites(self):
        r = [{"index": 0, "text": "（沉稳地）我们对胜利感到满意。"}, {"index": 1, "text": "（沉稳地）下一场我们会更专注。"}]
        self.assertIsNone(SemanticGuard.validate_rewrites(SAMPLE, r))

    def test_count_mismatch(self):
        r = [{"index": 0, "text": "x"}]
        self.assertIsNotNone(SemanticGuard.validate_rewrites(SAMPLE, r))

    def test_duplicate_and_missing_index(self):
        self.assertIsNotNone(SemanticGuard.validate_rewrites(SAMPLE, [
            {"index": 0, "text": "a"}, {"index": 0, "text": "b"}]))
        self.assertIsNotNone(SemanticGuard.validate_rewrites(SAMPLE, [
            {"index": 0, "text": "a"}, {"index": 99, "text": "b"}]))

    def test_empty_rewrite_rejected(self):
        self.assertIsNotNone(SemanticGuard.validate_rewrites(SAMPLE, [
            {"index": 0, "text": ""}, {"index": 1, "text": "b"}]))

    def test_rich_text_strip(self):
        self.assertEqual(SemanticGuard.strip_tags("<b>hi</b> world"), "hi world")

    def test_actions_must_be_empty(self):
        self.assertIsNone(SemanticGuard.validate_actions(SAMPLE, []))
        self.assertIsNotNone(SemanticGuard.validate_actions(SAMPLE, ["raise_morale"]))


class TestLlmParse(unittest.TestCase):
    def test_parse_ok(self):
        raw = "[0] 我们做得很好。\n[1] 保持专注。\n"
        out = parse_llm_rewrites(raw)
        self.assertEqual(out, [{"index": 0, "text": "我们做得很好。"}, {"index": 1, "text": "保持专注。"}])

    def test_parse_empty_raises(self):
        with self.assertRaises(ValueError):
            parse_llm_rewrites("no brackets here")


class TestFailOpen(unittest.TestCase):
    def test_gateway_unavailable(self):
        # 未配置环境变量 -> available=False -> sidecar 走确定性兜底
        os.environ.pop("FMDL_ENDPOINT", None)
        os.environ.pop("FMDL_MODEL", None)
        gw = LlmGateway()
        self.assertFalse(gw.available)


if __name__ == "__main__":
    unittest.main(verbosity=2)
