# -*- coding: utf-8 -*-
"""P8：场景 × 语言回归矩阵。

对每个核心对话场景 + 中/英语言，验证：
  * 选项数量/顺序不变；绑定保留；
  * 输出非空且保持内容（fail-open 兜底路径也满足）；
  * 语义守卫通过。
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src" / "sidecar"))

from sidecar import DeterministicRewriter, SemanticGuard

SCENES = ["press_conference", "team_talk", "player_chat", "tunnel_interview", "agent_meeting", "default"]
LANGS = ["zh", "en"]
TEXTS = {
    "zh": ["我们做得很好。", "下一场要更专注。"],
    "en": ["We did well.", "Next match we focus more."],
}


class TestSceneLanguageMatrix(unittest.TestCase):
    def run_matrix(self, scene: str, lang: str) -> None:
        opts = [{"index": i, "text": t, "binding": f"btn{i}"} for i, t in enumerate(TEXTS[lang])]
        request = {"scene": scene, "language": lang, "options": opts}
        rewrites = DeterministicRewriter().rewrite(request)
        # 数量/顺序/绑定
        self.assertEqual([r["index"] for r in rewrites], [0, 1], f"{scene}/{lang}")
        self.assertEqual([r["binding"] for r in rewrites], ["btn0", "btn1"], f"{scene}/{lang}")
        # 语义守卫
        self.assertIsNone(SemanticGuard.validate_rewrites(request, rewrites), f"{scene}/{lang}")
        # 内容保持
        for r, src in zip(rewrites, opts):
            self.assertNotEqual(SemanticGuard.strip_tags(r["text"]), "", f"{scene}/{lang}")

    def test_all_scenes_all_langs(self):
        for scene in SCENES:
            for lang in LANGS:
                with self.subTest(scene=scene, lang=lang):
                    self.run_matrix(scene, lang)


if __name__ == "__main__":
    unittest.main(verbosity=2)
