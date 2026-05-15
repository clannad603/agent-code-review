import asyncio
import json
from json import JSONDecodeError
from typing import List, Optional

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate

from app.config import get_settings
from app.diff_parser import first_added_containing, first_added_line, first_changed_line, finding_line
from app.models import AgentMessage, Finding

REVIEW_OUTPUT_SCHEMA = json.dumps(
    {
        "summary": "...",
        "confidence": 0.8,
        "findings": [
            {
                "file": "...",
                "line": 1,
                "diff_line": 1,
                "severity": "info|warning|error",
                "title": "...",
                "detail": "...",
                "suggestion": "...",
            }
        ],
    },
    ensure_ascii=False,
)


class ReviewAgent:
    agent_id = "style"
    agent_name = "审查 Agent"
    color = "#94A3B8"

    def __init__(
        self,
        system_prompt: str,
        llm: Optional[BaseChatModel] = None,
        llm_timeout_seconds: float = 8.0,
    ) -> None:
        self.system_prompt = system_prompt
        self.llm = llm
        self.llm_timeout_seconds = llm_timeout_seconds
        # 裁判注入的调优提示，下一轮审查时拼入 system prompt
        self.tuning_prompt: str = ""

    async def review(self, diff: str, round_no: int, peer_messages: List[AgentMessage]) -> AgentMessage:
        if self.llm is not None:
            try:
                return await asyncio.wait_for(
                    self._review_with_langchain(diff, round_no, peer_messages),
                    timeout=self.llm_timeout_seconds,
                )
            except asyncio.TimeoutError:
                summary = self._fallback_reason(
                    f"LLM 调用超过 {self.llm_timeout_seconds:g} 秒，使用{self.agent_name}规则降级。",
                    diff,
                    peer_messages,
                )
                return self._fallback_message(diff, round_no, peer_messages, summary)
            except Exception as exc:
                summary = self._fallback_reason(
                    f"LLM 调用失败，使用{self.agent_name}规则降级：{exc.__class__.__name__}。",
                    diff,
                    peer_messages,
                )
                return self._fallback_message(diff, round_no, peer_messages, summary)
        return self._fallback_message(diff, round_no, peer_messages)

    async def _review_with_langchain(
        self,
        diff: str,
        round_no: int,
        peer_messages: List[AgentMessage],
    ) -> AgentMessage:
        system = self.system_prompt
        if self.tuning_prompt:
            system = f"{self.tuning_prompt}\n\n{system}"
        prompt = ChatPromptTemplate.from_messages(
            [
                ("system", system),
                (
                    "human",
                    "\n".join(
                        [
                            "你是代码审查多 Agent 团队的一员。",
                            "请只输出 JSON，不要使用 Markdown。",
                            "line 表示变更后文件行号，diff_line 表示当前 diff 文本中的可见行号。",
                            "JSON schema: {json_schema}",
                            "当前轮次：{round_no}",
                            "同行意见：{peer_context}",
                            "待审查 diff：\n{diff}",
                        ]
                    ),
                ),
            ]
        )
        chain = prompt | self.llm | StrOutputParser()
        raw = await chain.ainvoke(
            {
                "json_schema": REVIEW_OUTPUT_SCHEMA,
                "round_no": round_no,
                "peer_context": self._format_peer_messages(peer_messages),
                "diff": diff[: get_settings().llm_diff_max_chars],
            }
        )
        data = self._parse_json(raw)
        findings = self._parse_findings(data.get("findings", []))
        return AgentMessage(
            agent_id=self.agent_id,
            agent_name=self.agent_name,
            color=self.color,
            round=round_no,
            summary=str(data.get("summary", "")).strip() or self._fallback_summary(diff, peer_messages),
            findings=findings,
            confidence=self._parse_confidence(data.get("confidence", 0.78)),
        )

    def _fallback_message(
        self,
        diff: str,
        round_no: int,
        peer_messages: List[AgentMessage],
        summary: Optional[str] = None,
    ) -> AgentMessage:
        summary = summary or self._fallback_summary(diff, peer_messages)
        return AgentMessage(
            agent_id=self.agent_id,
            agent_name=self.agent_name,
            color=self.color,
            round=round_no,
            summary=summary,
            findings=self._fallback_findings(diff),
            confidence=0.74,
        )

    def _format_peer_messages(self, peer_messages: List[AgentMessage]) -> str:
        if not peer_messages:
            return "暂无同行意见，这是第一轮独立审查。"
        return "\n".join(
            f"- {message.agent_name} 第{message.round}轮：{message.summary}"
            for message in peer_messages[-9:]
        )

    def _parse_json(self, raw: str) -> dict:
        try:
            return json.loads(raw)
        except JSONDecodeError:
            start = raw.find("{")
            end = raw.rfind("}")
            if start >= 0 and end > start:
                try:
                    return json.loads(raw[start : end + 1])
                except JSONDecodeError:
                    pass
            return {
                "summary": f"模型返回了非 JSON 内容，已作为审查摘要展示：{raw.strip()[:240]}",
                "confidence": 0.58,
                "findings": [],
            }

    def _parse_findings(self, raw_findings) -> List[Finding]:
        findings = []
        if not isinstance(raw_findings, list):
            return findings
        for item in raw_findings:
            if not isinstance(item, dict):
                continue
            try:
                findings.append(Finding(**item))
            except ValueError:
                continue
        return findings

    def _finding_at(self, diff: str, title: str, detail: str, suggestion: str, severity: str = "info", *needles: str) -> Finding:
        location = first_added_containing(diff, *needles) if needles else first_changed_line(diff)
        return Finding(
            file=location.file,
            line=finding_line(location),
            diff_line=location.diff_line,
            severity=severity,
            title=title,
            detail=detail,
            suggestion=suggestion,
        )

    def _first_added_finding(
        self,
        diff: str,
        title: str,
        detail: str,
        suggestion: str,
        severity: str = "info",
    ) -> Finding:
        location = first_added_line(diff)
        return Finding(
            file=location.file,
            line=finding_line(location),
            diff_line=location.diff_line,
            severity=severity,
            title=title,
            detail=detail,
            suggestion=suggestion,
        )

    def _parse_confidence(self, raw_confidence) -> float:
        try:
            value = float(raw_confidence)
        except (TypeError, ValueError):
            return 0.78
        return max(0.0, min(1.0, value))

    def _fallback_summary(self, diff: str, peer_messages: List[AgentMessage]) -> str:
        if peer_messages:
            return "已参考同行意见，补充本维度风险并收敛结论。"
        if "execute(" in diff or "select *" in diff.lower():
            return "发现数据库访问相关变更，需要重点检查参数、边界和错误路径。"
        return "当前 diff 未命中高风险模式，建议继续保持小步提交。"

    def _fallback_findings(self, diff: str) -> List[Finding]:
        return []

    def _fallback_reason(self, reason: str, diff: str, peer_messages: List[AgentMessage]) -> str:
        return f"{reason}{self._fallback_summary(diff, peer_messages)}"

    def _changed_line_count(self, diff: str) -> int:
        return sum(1 for line in diff.splitlines() if self._is_changed_line(line))

    def _added_lines(self, diff: str) -> List[str]:
        return [line[1:] for line in diff.splitlines() if line.startswith("+") and not line.startswith("+++")]

    def _touched_files(self, diff: str) -> List[str]:
        files = []
        for line in diff.splitlines():
            if not line.startswith("diff --git "):
                continue
            parts = line.split()
            if len(parts) >= 4:
                files.append(parts[3].removeprefix("b/"))
        return files

    def _has_test_changes(self, diff: str) -> bool:
        files = " ".join(self._touched_files(diff)).lower()
        return any(pattern in files for pattern in ("test", "spec", "__tests__"))

    def _is_changed_line(self, line: str) -> bool:
        if line.startswith(("+++", "---")):
            return False
        return line.startswith(("+", "-"))
