from app.agents.base import ReviewAgent
from app.models import Finding


class StyleReviewer(ReviewAgent):
    agent_id = "style"
    agent_name = "风格审查 Agent"
    color = "#D4A574"

    def __init__(self, llm=None, llm_timeout_seconds: float = 8.0) -> None:
        super().__init__("关注命名、结构、类型注解、可读性和维护成本。", llm, llm_timeout_seconds)

    def _fallback_summary(self, diff: str, peer_messages):
        changed = self._changed_line_count(diff)
        files = len(self._touched_files(diff))
        if peer_messages:
            return f"结合同行意见复核可读性和提交粒度；当前约 {changed} 行变更，涉及 {files} 个文件。"
        return f"规则检查聚焦命名、结构和提交粒度；当前约 {changed} 行变更，涉及 {files} 个文件。"

    def _fallback_findings(self, diff: str):
        findings = []
        if len(diff.splitlines()) > 80:
            findings.append(
                self._first_added_finding(
                    diff,
                    "变更范围偏大",
                    "单次 diff 行数较多，审查成本升高。",
                    "拆分为更小的提交或补充模块说明。",
                    "info",
                )
            )
        if any(len(line) > 140 for line in self._added_lines(diff)):
            findings.append(
                self._finding_at(
                    diff,
                    "新增代码行过长",
                    "存在超过 140 字符的新增行，阅读和审查成本较高。",
                    "拆分表达式、提取变量或增加局部函数。",
                    "info",
                )
            )
        return findings
