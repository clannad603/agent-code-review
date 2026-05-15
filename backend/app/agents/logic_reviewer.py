from app.agents.base import ReviewAgent
from app.models import Finding


class LogicReviewer(ReviewAgent):
    agent_id = "logic"
    agent_name = "逻辑审查 Agent"
    color = "#7EC8E3"

    def __init__(self, llm=None, llm_timeout_seconds: float = 8.0) -> None:
        super().__init__("关注边界条件、算法效率、错误处理和业务一致性。", llm, llm_timeout_seconds)

    def _fallback_summary(self, diff: str, peer_messages):
        changed = self._changed_line_count(diff)
        if peer_messages:
            return f"结合同行意见复核边界条件、错误路径和测试覆盖；当前约 {changed} 行变更。"
        return f"规则检查聚焦空输入、异常路径、性能退化和测试覆盖；当前约 {changed} 行变更。"

    def _fallback_findings(self, diff: str):
        findings = []
        if 'get("q", "")' in diff or "get('q', '')" in diff:
            findings.append(
                self._finding_at(
                    diff,
                    "空输入路径需明确",
                    "默认空字符串可能触发非预期查询或全量结果。",
                    "为空输入增加短路返回和测试用例。",
                    "warning",
                    'get("q", "")',
                    "get('q', '')",
                )
            )
        if self._changed_line_count(diff) > 40 and not self._has_test_changes(diff):
            findings.append(
                self._first_added_finding(
                    diff,
                    "缺少配套测试变更",
                    "当前 diff 行数较多，但未检测到 test/spec 文件变更。",
                    "补充关键路径、边界条件和错误路径的回归测试。",
                    "warning",
                )
            )
        lowered = diff.lower()
        if "except" in lowered and "pass" in lowered:
            findings.append(
                self._finding_at(
                    diff,
                    "异常可能被静默吞掉",
                    "diff 中同时出现 except 和 pass，可能隐藏真实失败原因。",
                    "记录异常、返回明确错误或补充失败分支测试。",
                    "warning",
                    "pass",
                    "except",
                )
            )
        return findings
