"""低成本品牌内容矩阵与月度传播节奏 Agent 的业务领域。"""
from __future__ import annotations

import json
from copy import deepcopy
from typing import Any, Dict, Tuple

from app.agent import AgentError

AGENT_NAME = "brand-content-agent"
BUSINESS_TASK = "可持续运转的低成本品牌内容矩阵与月度传播节奏：选题、一稿多用、排期与复用率核算"
TARGET_USER = "品牌市场负责人、内容运营、增长运营"
DECISION_KEYS = ("topics", "calendar", "summary")
REVIEW_KEYS = ("approved", "adjustments", "review_note")

PLATFORMS = ["公众号", "视频号", "知乎", "小红书", "企微社群"]
SAMPLE_TASK = {
    "brand": "企业服务与获客 Agent 套件",
    "positioning": "面向企业服务团队的可验收 Agent 交付方法",
    "month": "2026-12",
    "focus": ["Agent 交付验收方法", "行业获客地图", "交付健康度看板"],
    "channels": ["公众号", "视频号", "知乎", "企微社群"],
    "weekly_output_limit": 6,
}
VARIATION = {"channels": ["公众号", "企微社群"], "weekly_output_limit": 2,
             "focus": ["交付健康度看板"]}

SYSTEM_DECISION = """你是低成本品牌内容矩阵专家。必须只输出 JSON 对象，字段：
- topics: 非空数组，每项含 id、title、angle、core_point、source_focus(须来自给定 focus)
- calendar: 非空数组，每项含 topic_id、channel(须来自给定 channels)、week(1-4)、format、reuse_from(可为空字符串)、goal
- summary: 一句话传播判断
要求一稿多用：同一个 topic_id 应出现在多个 channel，并标明复用来源，降低生产成本。"""

SYSTEM_REVIEW = """你是内容矩阵与品牌一致性复核专家。必须只输出 JSON 对象，字段：
- approved: 布尔值
- adjustments: 数组，每项含 topic_id、field、new_value、reason；无调整时填 [{"topic_id":"无","field":"无","new_value":"无","reason":"排期与复用合理"}]
- review_note: 一句话复核结论
重点核对：周产出是否超产能、所有渠道是否覆盖、复用是否真实存在、标题是否偏离品牌定位。"""


def validate_task(task: Dict[str, Any]):
    if not isinstance(task, dict):
        raise AgentError("BAD_TASK", "任务必须是 JSON 对象", "参照 examples/task.json")
    for k in ("brand", "positioning", "focus", "channels"):
        if not task.get(k):
            raise AgentError("MISSING_FIELD", "缺 " + k, "补齐品牌定位、月度重点与渠道")
    if not isinstance(task["focus"], list) or not isinstance(task["channels"], list):
        raise AgentError("BAD_LISTS", "focus 与 channels 须为数组", "给出非空数组")
    if not isinstance(task.get("weekly_output_limit"), (int, float)) or task["weekly_output_limit"] <= 0:
        raise AgentError("BAD_LIMIT", "weekly_output_limit 须为正数", "填写每周最多产出条数")


def decision_prompt(task: Dict[str, Any]) -> Tuple[str, str]:
    return SYSTEM_DECISION, ("品牌月度输入：\n" + json.dumps(task, ensure_ascii=False, indent=2)
                             + "\n\n可选平台：" + json.dumps(PLATFORMS, ensure_ascii=False))


def execute_plan(task: Dict[str, Any], decision: Dict[str, Any], store) -> Dict[str, Any]:
    """工具 1：消费模型选题与排期决策，校验渠道/周次，计算一稿多用复用线索。"""
    topics = decision["topics"]
    calendar = decision["calendar"]
    if not isinstance(topics, list) or not topics or not isinstance(calendar, list) or not calendar:
        raise AgentError("BAD_DECISION", "topics 与 calendar 须为非空数组", "重新生成内容决策")
    channels = set(task["channels"])
    focus = set(task["focus"])
    t_ids = {t.get("id") for t in topics if isinstance(t, dict)}
    norm = []
    for c in calendar:
        if not isinstance(c, dict) or c.get("topic_id") not in t_ids or c.get("channel") not in channels:
            continue
        row = deepcopy(c)
        row["week"] = max(1, min(4, int(row.get("week") or 1)))
        norm.append(row)
    if not norm:
        raise AgentError("BAD_CALENDAR", "排期未命中任何给定选题与渠道", "确保 topic_id 与 channel 均来自输入")
    for t in topics:
        if isinstance(t, dict) and t.get("source_focus") not in focus:
            t["source_focus"] = next(iter(focus))
    return {"topics": topics, "calendar": norm, "summary": decision.get("summary", ""),
            "brand": task["brand"], "month": task["month"], "channels": task["channels"]}


def review_prompt(task: Dict[str, Any], decision: Dict[str, Any], artifact: Dict[str, Any]) -> Tuple[str, str]:
    return SYSTEM_REVIEW, ("输入：" + json.dumps(task, ensure_ascii=False)
                           + "\n\n决策：" + json.dumps(decision, ensure_ascii=False)
                           + "\n\n内容矩阵：" + json.dumps(artifact, ensure_ascii=False))


def apply_review(task: Dict[str, Any], decision: Dict[str, Any], artifact: Dict[str, Any],
                 review: Dict[str, Any], store) -> Dict[str, Any]:
    """工具 2：消费复核决定，生成月度内容日历与复用率、产能指标。"""
    calendar = deepcopy(artifact["calendar"])
    applied = []
    for adj in (review.get("adjustments") or []):
        if not isinstance(adj, dict) or adj.get("topic_id") == "无":
            continue
        for c in calendar:
            if c.get("topic_id") == adj.get("topic_id") and adj.get("field") in c:
                c[adj["field"]] = adj.get("new_value")
                applied.append({"topic_id": c["topic_id"], "field": adj["field"], "reason": adj.get("reason", "")})
    by_topic = {}
    for c in calendar:
        by_topic.setdefault(c["topic_id"], []).append(c)
    reused = sum(1 for items in by_topic.values() if len(items) > 1)
    reuse_rate = round(reused / max(1, len(by_topic)), 4)
    limit = int(task["weekly_output_limit"])
    weekly = {w: sum(1 for c in calendar if c["week"] == w) for w in range(1, 5)}
    deliv = {
        "topics": artifact["topics"],
        "monthly_calendar": calendar,
        "weekly_load": weekly,
        "channel_coverage": {ch: sum(1 for c in calendar if c["channel"] == ch) for ch in task["channels"]},
        "review_note": review.get("review_note", ""),
        "approved": bool(review.get("approved")),
    }
    metrics = {
        "topic_count": len(artifact["topics"]),
        "post_count": len(calendar),
        "channel_count": sum(1 for v in deliv["channel_coverage"].values() if v > 0),
        "reused_topic_count": reused,
        "reuse_rate": reuse_rate,
        "max_weekly_load": max(weekly.values()),
        "within_capacity": int(max(weekly.values()) <= limit),
        "review_adjustments": len(applied),
    }
    return {"deliverables": deliv, "metrics": metrics, "review_note": review.get("review_note", "")}


def render_report(result: Dict[str, Any]) -> str:
    d, m = result["deliverables"], result["metrics"]
    lines = ["# " + result["agent"] + " · 月度内容矩阵与传播节奏", "",
             "**品牌**：" + str(result["input"]["brand"]) + "｜**月份**：" + str(result["input"]["month"]),
             "**复核结论**：" + ("通过" if d["approved"] else "需人工复核") + " — " + d["review_note"],
             "", "## 选题清单", "", "| ID | 标题 | 切入角度 | 核心观点 | 来源重点 |", "|---|---|---|---|---|"]
    for t in d["topics"]:
        lines.append("| " + " | ".join([str(t.get(k, "")) for k in ("id", "title", "angle", "core_point", "source_focus")]) + " |")
    lines += ["", "## 月度排期", "", "| 周 | 渠道 | 选题 | 形式 | 复用来源 | 目标 |", "|---|---|---|---|---|---|"]
    for c in sorted(d["monthly_calendar"], key=lambda x: (x["week"], x["channel"])):
        lines.append("| " + " | ".join([str(c.get(k, "")) for k in ("week", "channel", "topic_id", "format", "reuse_from", "goal")]) + " |")
    lines += ["", "## 量化验收指标", "", "```json", json.dumps(m, ensure_ascii=False, indent=2), "```"]
    return "\n".join(lines) + "\n"


def suggested_decision_for_test(task: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "topics": [{"id": "T1", "title": "月度重点解读", "angle": "方法论", "core_point": "可验收交付",
                    "source_focus": task["focus"][0]}],
        "calendar": [{"topic_id": "T1", "channel": ch, "week": 1, "format": "图文",
                      "reuse_from": "" if i == 0 else "T1-首版", "goal": "触达"} for i, ch in enumerate(task["channels"])],
        "summary": "一稿多用降低内容生产成本",
    }
