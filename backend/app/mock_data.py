from typing import List

from app.models import AgentMessage, DebateEvent, Finding, ReviewReport, TuningHint

SAMPLE_DIFF = """diff --git a/api/search.py b/api/search.py
@@ -8,11 +8,18 @@ def search_documents(request):
-    query = request.args.get("q")
-    sql = "select * from docs where title like '%" + query + "%'"
-    rows = db.execute(sql)
+    query = request.args.get("q", "")
+    rows = db.execute(
+        "select * from docs where title like :query",
+        {"query": f"%{query}%"},
+    )
     return {"items": rows}
"""

AGENT_META = {
    "style": ("风格审查 Agent", "#D4A574"),
    "logic": ("逻辑审查 Agent", "#7EC8E3"),
    "security": ("安全审查 Agent", "#5B8C5A"),
    "judge": ("裁判 Agent", "#E8DCC8"),
}


def _finding(file: str, line: int, severity: str, title: str, detail: str, suggestion: str, diff_line: int) -> Finding:
    return Finding(file=file, line=line, diff_line=diff_line, severity=severity, title=title, detail=detail, suggestion=suggestion)


def build_mock_messages() -> List[AgentMessage]:
    return [
        AgentMessage(
            agent_id="style",
            agent_name=AGENT_META["style"][0],
            color=AGENT_META["style"][1],
            round=1,
            summary="命名和结构整体清晰，但查询参数缺少显式清洗说明。",
            findings=[
                _finding("api/search.py", 8, "info", "参数处理可读性不足", "默认值为空字符串可行，但缺少长度约束。", "增加 query 长度校验并抽出解析函数。", 6)
            ],
            confidence=0.72,
        ),
        AgentMessage(
            agent_id="logic",
            agent_name=AGENT_META["logic"][0],
            color=AGENT_META["logic"][1],
            round=1,
            summary="空查询会触发全量模糊匹配，可能造成性能抖动。",
            findings=[
                _finding("api/search.py", 8, "warning", "空查询未短路", "空字符串会匹配大部分记录。", "当 query 为空时直接返回空结果或热门默认结果。", 6)
            ],
            confidence=0.84,
        ),
        AgentMessage(
            agent_id="security",
            agent_name=AGENT_META["security"][0],
            color=AGENT_META["security"][1],
            round=1,
            summary="参数化查询已经消除直接 SQL 注入，但仍缺少输入长度限制。",
            findings=[
                _finding("api/search.py", 10, "warning", "输入缺少长度限制", "过长 query 可能造成数据库压力。", "限制 query 长度并记录异常请求。", 9)
            ],
            confidence=0.88,
        ),
        AgentMessage(
            agent_id="style",
            agent_name=AGENT_META["style"][0],
            color=AGENT_META["style"][1],
            round=2,
            summary="采纳逻辑 Agent 意见，建议将校验与 SQL 调用分层。",
            confidence=0.82,
        ),
        AgentMessage(
            agent_id="logic",
            agent_name=AGENT_META["logic"][0],
            color=AGENT_META["logic"][1],
            round=2,
            summary="补充：模糊查询应考虑索引策略，否则高频场景仍会退化。",
            findings=[
                _finding("api/search.py", 9, "info", "缺少查询策略说明", "LIKE 前缀通配可能无法命中普通索引。", "评估全文索引或限制前缀匹配。", 8)
            ],
            confidence=0.86,
        ),
        AgentMessage(
            agent_id="security",
            agent_name=AGENT_META["security"][0],
            color=AGENT_META["security"][1],
            round=2,
            summary="同意需要限流与长度约束；注入风险已从高风险降为低风险。",
            confidence=0.9,
        ),
    ]


def build_report() -> ReviewReport:
    findings = [finding for msg in build_mock_messages() for finding in msg.findings]
    hints = [
        TuningHint(
            target_agent="security",
            prompt="本轮重点检查所有外部参数入口，包括间接数据流和长度约束。",
            reason="安全 Agent 首轮只覆盖注入风险，遗漏资源耗尽类风险。",
            coverage_before=68,
            coverage_after=86,
        )
    ]
    return ReviewReport(
        verdict="needs_changes",
        summary="变更修复了核心 SQL 注入问题，但仍需补充空查询短路、长度限制和索引策略说明后再合并。",
        findings=findings,
        tuning_hints=hints,
        quality_score=86,
    )


def build_mock_events(task_id: str) -> List[DebateEvent]:
    events: List[DebateEvent] = []
    for round_no in [1, 2]:
        events.append(DebateEvent(type="round_start", task_id=task_id, round=round_no, message=f"第 {round_no} 轮辩论开始"))
        for message in [m for m in build_mock_messages() if m.round == round_no]:
            events.append(DebateEvent(type="agent_output", task_id=task_id, round=round_no, agent_message=message))
        events.append(DebateEvent(type="judge_comment", task_id=task_id, round=round_no, message="裁判已收集意见并更新覆盖率评估。"))
        events.append(DebateEvent(type="round_end", task_id=task_id, round=round_no, message=f"第 {round_no} 轮辩论结束"))
    events.append(DebateEvent(type="review_complete", task_id=task_id, round=2, report=build_report(), message="审查完成"))
    return events
