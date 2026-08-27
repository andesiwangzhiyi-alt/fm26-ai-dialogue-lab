# -*- coding: utf-8 -*-
"""P9 原型：自由输入 → 受约束意图 → 确定性动作映射（白名单 + 用户确认门控）。

边界（docs/roadmap.md P9）：
  * LLM 只产生意图标签；游戏状态变更由确定性桥接层映射到 FM 原生动作。
  * 动作白名单：未列入的动作一律拒绝；任何动作执行前必须用户确认。
  * 本模块为规则版原型（确定性、可测试）；后续可换 LLM 分类器，但白名单与确认门控不变。
"""
from __future__ import annotations

import re
from typing import Dict, List, Optional, Tuple

# 白名单：intent -> FM 原生动作（确定性桥接层执行；首版只定义、不真改游戏状态）
ACTION_WHITELIST: Dict[str, str] = {
    "praise_team": "fm_action:team_talk.praise",       # 队会表扬
    "praise_player": "fm_action:player_chat.praise",   # 球员谈话表扬
    "warn_player": "fm_action:player_chat.warn",       # 球员谈话警告
    "promise": "fm_action:press.promise",              # 发布会承诺（白名单外不出现具体承诺对象）
    "decline": "fm_action:press.decline",              # 发布会拒评
    "ask_followup": "fm_action:press.ask",             # 追问
}
# 明确禁止的动作类别（即使模型输出也不映射）
FORBIDDEN_ACTIONS = {"direct_morale_set", "direct_promise_set", "contract_change", "transfer_bid", "save_mutation"}


class IntentClassifier:
    """规则版意图分类器：返回 (intent, confidence)。confidence<0.6 视为未分类。"""

    RULES: List[Tuple[str, List[str]]] = [
        ("praise_team", ["我们", "大家", "全队", "表现", "赢了", "胜利", "好样的", "满意"]),
        ("praise_player", ["你", "个人", "发挥", "进球", "助攻", "表现很好", "出色"]),
        ("warn_player", ["警告", "注意", "纪律", "不能再", "状态", "低迷", "不满"]),
        ("promise", ["承诺", "保证", "一定", "会做到", "我答应"]),
        ("decline", ["无可奉告", "不评论", "拒评", "不方便", "不予置评"]),
        ("ask_followup", ["详细", "说说", "为什么", "接下来", "怎么看"]),
    ]

    def classify(self, text: str) -> Tuple[str, float]:
        for intent, kws in self.RULES:
            hits = sum(1 for k in kws if k in text)
            if hits >= 1:
                conf = min(0.95, 0.6 + 0.1 * hits)
                return intent, round(conf, 2)
        return "unknown", 0.0


class ActionMapper:
    """确定性桥接层：intent -> 白名单动作；校验、拒绝、确认门控。"""

    def __init__(self) -> None:
        self.pending_confirmation: List[Dict] = []

    def map(self, intent: str, payload: Optional[Dict] = None) -> Optional[str]:
        if intent in FORBIDDEN_ACTIONS:
            return None
        return ACTION_WHITELIST.get(intent)

    def propose(self, text: str, speaker: str = "user") -> Dict:
        """自由输入 → 意图 → 动作提案（状态未变）。"""
        intent, conf = IntentClassifier().classify(text)
        action = self.map(intent)
        proposal = {
            "intent": intent,
            "confidence": conf,
            "action": action,
            "requires_confirmation": action is not None,
            "approved": False,  # 未确认，任何状态都不变
        }
        if action:
            self.pending_confirmation.append(proposal)
        return proposal

    def confirm(self, proposal_id: int) -> Dict:
        """用户确认后，才允许桥接层执行（执行本身由 FM 侧确定性代码完成）。"""
        if proposal_id >= len(self.pending_confirmation):
            return {"ok": False, "error": "no such proposal"}
        p = self.pending_confirmation[proposal_id]
        if not p["requires_confirmation"]:
            return {"ok": False, "error": "nothing to confirm"}
        p["approved"] = True
        return {"ok": True, "action": p["action"], "note": "由确定性桥接层执行"}


def reject_unknown(text: str) -> bool:
    intent, conf = IntentClassifier().classify(text)
    return intent == "unknown" or conf < 0.6
