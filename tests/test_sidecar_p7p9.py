# -*- coding: utf-8 -*-
"""P7/P9 单元测试：缓存、熔断、指标、意图分类、动作白名单与确认门控。"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src" / "sidecar"))

from actions import ActionMapper, IntentClassifier, reject_unknown
from sidecar import CircuitBreaker, Metrics, TtlCache

SAMPLE = {
    "scene": "player_chat",
    "language": "zh",
    "options": [{"index": 0, "text": "你要努力训练。", "binding": "b0"}],
}


class TestTtlCache(unittest.TestCase):
    def test_hit_and_miss(self):
        c = TtlCache(ttl_seconds=60)
        self.assertIsNone(c.get(SAMPLE))
        c.put(SAMPLE, {"rewrites": [], "actions": []})
        self.assertIsNotNone(c.get(SAMPLE))

    def test_same_key_different_request(self):
        c = TtlCache()
        r2 = dict(SAMPLE, options=[{"index": 1, "text": "x", "binding": "b1"}])
        c.put(SAMPLE, {})
        self.assertIsNone(c.get(r2))  # 不同 options -> 不同键


class TestCircuitBreaker(unittest.TestCase):
    def test_opens_after_threshold(self):
        cb = CircuitBreaker(failure_threshold=3, cooldown_seconds=30)
        self.assertFalse(cb.open)
        cb.record_failure(); cb.record_failure()
        self.assertFalse(cb.open)
        cb.record_failure()
        self.assertTrue(cb.open)
        cb.record_success()
        self.assertFalse(cb.open)


class TestMetrics(unittest.TestCase):
    def test_percentiles(self):
        m = Metrics(window=100)
        for lat in [10, 20, 30, 40, 50, 60, 70, 80, 90, 100]:
            m.record(lat, ok=True)
        s = m.summary()
        self.assertEqual(s["total"], 10)
        self.assertIsNotNone(s["p50_ms"])
        self.assertIsNotNone(s["p95_ms"])
        self.assertLessEqual(s["p50_ms"], s["p95_ms"])

    def test_fail_open_count(self):
        m = Metrics()
        m.record(5, ok=True)
        m.record(6, ok=False)
        self.assertEqual(m.summary()["fail_open"], 1)


class TestIntentClassifier(unittest.TestCase):
    def test_praise_and_unknown(self):
        intent, conf = IntentClassifier().classify("我们这场表现很好")
        self.assertEqual(intent, "praise_team")
        self.assertGreaterEqual(conf, 0.6)
        intent2, _ = IntentClassifier().classify("zzz 完全无关的随机词")
        self.assertEqual(intent2, "unknown")
        self.assertTrue(reject_unknown("zzz 无关内容"))


class TestActionMapper(unittest.TestCase):
    def test_whitelist_and_gate(self):
        m = ActionMapper()
        p = m.propose("我们这场表现很好，全队满意")
        self.assertEqual(p["intent"], "praise_team")
        self.assertEqual(p["action"], "fm_action:team_talk.praise")
        self.assertTrue(p["requires_confirmation"])
        self.assertFalse(p["approved"])  # 未确认不改状态
        r = m.confirm(len(m.pending_confirmation) - 1)
        self.assertTrue(r["ok"])

    def test_forbidden_rejected(self):
        m = ActionMapper()
        self.assertIsNone(m.map("direct_morale_set"))
        self.assertIsNone(m.map("save_mutation"))

    def test_no_confirmation_for_unknown(self):
        m = ActionMapper()
        p = m.propose("今天天气不错")
        self.assertIsNone(p["action"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
