import asyncio
import json
from json import JSONDecodeError
from typing import List, Optional

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate

from app.models import AgentMessage, Dimension, Finding, ReviewReport, TuningHint

JUDGE_OUTPUT_SCHEMA = json.dumps(
    {
        "summary": "审查总结，简要概括本次代码变更的整体质量",
        "verdict": "approve|needs_changes|reject",
        "quality_score": 78,
        "converged": True,
        "dimensions": [
            {
                "name": "security",
                "label": "安全性",
                "score": 82,
                "summary": "该维度发现的主要问题及评估",
                "severity": "info|warning|error",
            }
        ],
        "tuning_hints": [
            {
                "target_agent": "security",
                "prompt": "下轮审查的提示词",
                "reason": "为什么需要这个调整",
                "coverage_before": 70,
                "coverage_after": 85,
            }
        ],
    },
    ensure_ascii=False,
)


JUDGE_SYSTEM_PROMPT = """你是代码审查团队的裁判 Agent。你的职责是：

1. 综合三位审查 Agent（风格、逻辑、安全）的结论
2. 从多个维度评估代码质量（安全性、可维护性、性能、可靠性、可读性）
3. 检测各 Agent 之间是否存在意见分歧
4. 判断是否已达成收敛（所有 Agent 意见一致）
5. 生成最终裁决和评分

评分规则：
- 每个维度 0-100 分
- 综合质量分 = 各维度加权平均
- 如果 Agent 之间存在重大分歧，converged = false
- 如果未收敛，verdict 应偏向保守

只输出 JSON，不要 Markdown，不要额外说明。"""


JUDGE_HUMAN_TEMPLATE = """你需基于以下审查结果生成最终报告。

{agent_reports}

当前轮次：第 {round_no} 轮
是否已有多轮历史：{has_history}

JSON schema:
{json_schema}"""


class JudgeAgent:
    agent_id = "judge"
    agent_name = "裁判 Agent"
    color = "#E8DCC8"

    def __init__(
        self,
        llm: Optional[BaseChatModel] = None,
        llm_timeout_seconds: float = 12.0,
    ) -> None:
        self.llm = llm
        self.llm_timeout_seconds = llm_timeout_seconds

    async def build_report(
        self,
        messages: List[AgentMessage],
        round_no: int = 1,
        diff: str = "",
        tuning_hints: Optional[List[TuningHint]] = None,
    ) -> ReviewReport:
        findings = self._unique_findings(messages)
        if self.llm is not None:
            try:
                report = await asyncio.wait_for(
                    self._build_with_llm(messages, round_no, diff),
                    timeout=self.llm_timeout_seconds,
                )
                # 用 orchestrator 注入的真实调优提示替换 LLM 生成的
                if tuning_hints:
                    report.tuning_hints = tuning_hints
                return report
            except asyncio.TimeoutError:
                pass
            except Exception:
                pass
        report = self._build_rule_based(findings, messages)
        if tuning_hints:
            report.tuning_hints = tuning_hints
        return report

    async def _build_with_llm(
        self,
        messages: List[AgentMessage],
        round_no: int,
        diff: str,
    ) -> ReviewReport:
        prompt = ChatPromptTemplate.from_messages(
            [
                ("system", JUDGE_SYSTEM_PROMPT),
                ("human", JUDGE_HUMAN_TEMPLATE),
            ]
        )
        chain = prompt | self.llm | StrOutputParser()
        raw = await chain.ainvoke(
            {
                "agent_reports": self._format_agent_reports(messages, diff),
                "round_no": round_no,
                "has_history": "是" if round_no > 1 else "否",
                "json_schema": JUDGE_OUTPUT_SCHEMA,
            }
        )
        data = self._parse_json(raw)
        return ReviewReport(
            verdict=data.get("verdict", "needs_changes"),
            summary=str(data.get("summary", "")),
            findings=self._unique_findings(messages),
            quality_score=max(0, min(100, int(data.get("quality_score", 75)))),
            converged=bool(data.get("converged", True)),
            dimensions=self._parse_dimensions(data.get("dimensions", [])),
            tuning_hints=self._parse_hints(data.get("tuning_hints", [])),
        )

    def _format_agent_reports(self, messages: List[AgentMessage], diff: str) -> str:
        lines = [f"审查的 diff:\n{diff[:2000]}", "\n各 Agent 审查报告："]
        for msg in messages:
            lines.append(f"\n--- {msg.agent_name} (第{msg.round}轮, 置信度{msg.confidence:.0%}) ---")
            lines.append(f"摘要: {msg.summary}")
            if msg.findings:
                for f in msg.findings:
                    lines.append(f"  [{f.severity.upper()}] {f.file}:{f.line} - {f.title}")
                    lines.append(f"    详情: {f.detail}")
                    lines.append(f"    建议: {f.suggestion}")
        return "\n".join(lines)

    def _build_rule_based(
        self,
        findings: List[Finding],
        messages: List[AgentMessage],
    ) -> ReviewReport:
        """LLM 不可用时的规则降级。"""
        errors = [f for f in findings if f.severity == "error"]
        warnings = [f for f in findings if f.severity == "warning"]

        if errors:
            verdict = "reject"
        elif warnings:
            verdict = "needs_changes"
        else:
            verdict = "approve"

        base = 95
        severity_penalty = {"error": 12, "warning": 6, "info": 2}
        for f in findings:
            base -= severity_penalty.get(f.severity, 3)
        avg_confidence = sum(m.confidence for m in messages) / max(len(messages), 1)
        if avg_confidence > 0.85:
            base += 3
        elif avg_confidence < 0.6:
            base -= 5
        quality_score = max(40, min(100, base))

        dims = self._rule_dimensions(findings)
        hints = self._rule_hints(messages)

        parts = []
        if findings:
            parts.append(f"多 Agent 辩论共发现 {len(findings)} 个去重问题")
            if errors:
                parts.append(f"其中 {len(errors)} 个严重")
            if warnings:
                parts.append(f"{len(warnings)} 个警告")
            agents_used = sorted(set(m.agent_name for m in messages))
            parts.append(f"涉及 Agent: {'、'.join(agents_used)}")
        else:
            parts.append("三位审查 Agent 均未发现明显问题，可进入人工复核。")

        return ReviewReport(
            verdict=verdict,
            summary="；".join(parts) + "。",
            findings=findings,
            quality_score=quality_score,
            converged=True,
            dimensions=dims,
            tuning_hints=hints,
        )

    def _rule_dimensions(self, findings: List[Finding]) -> List[Dimension]:
        dim_map = {
            "security": Dimension(name="security", label="安全性", score=85, summary="基于规则检查", severity="info"),
            "maintainability": Dimension(name="maintainability", label="可维护性", score=78, summary="基于规则检查", severity="info"),
            "reliability": Dimension(name="reliability", label="可靠性", score=82, summary="基于规则检查", severity="info"),
            "readability": Dimension(name="readability", label="可读性", score=80, summary="基于规则检查", severity="info"),
        }
        for f in findings:
            if f.severity == "error":
                if f.title in ("疑似 SQL 拼接", "疑似敏感信息变更", "疑似不安全执行路径"):
                    dim_map["security"] = dim_map["security"].model_copy(
                        update={"score": max(0, dim_map["security"].score - 15), "severity": "error"}
                    )
                elif "测试" in f.title:
                    dim_map["reliability"] = dim_map["reliability"].model_copy(
                        update={"score": max(0, dim_map["reliability"].score - 12), "severity": "warning"}
                    )
                else:
                    dim_map["maintainability"] = dim_map["maintainability"].model_copy(
                        update={"score": max(0, dim_map["maintainability"].score - 10)}
                    )
            elif f.severity == "warning":
                for dim_name in ("security", "maintainability", "reliability", "readability"):
                    dim_map[dim_name] = dim_map[dim_name].model_copy(
                        update={"score": max(0, dim_map[dim_name].score - 4)}
                    )
        return list(dim_map.values())

    def _rule_hints(self, messages: List[AgentMessage]) -> List[TuningHint]:
        hints = []
        for msg in messages:
            if not msg.findings:
                continue
            coverage_before = int(msg.confidence * 70 + 15)
            coverage_after = min(100, coverage_before + (18 if msg.confidence < 0.7 else 6))
            titles = [f.title for f in msg.findings[:3]]
            if msg.agent_id == "security":
                prompt = f"重点复查注入防护和权限校验，当前关注: {'、'.join(titles)}"
            elif msg.agent_id == "logic":
                prompt = f"强化边界条件和错误路径检查，当前关注: {'、'.join(titles)}"
            elif msg.agent_id == "style":
                prompt = f"持续关注命名规范和代码可读性，当前关注: {'、'.join(titles)}"
            else:
                prompt = "结合本轮意见调整审查重点"
            hints.append(
                TuningHint(
                    target_agent=msg.agent_id,
                    prompt=prompt,
                    reason=f"{msg.agent_name} 发现 {len(msg.findings)} 个问题，置信度 {msg.confidence:.0%}",
                    coverage_before=coverage_before,
                    coverage_after=coverage_after,
                )
            )
        return hints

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
            return {"summary": raw.strip()[:200], "verdict": "needs_changes", "quality_score": 70}

    def _parse_dimensions(self, raw: list) -> List[Dimension]:
        return [
            Dimension(
                name=str(d.get("name", "unknown")),
                label=str(d.get("label", "未知维度")),
                score=max(0, min(100, int(d.get("score", 70)))),
                summary=str(d.get("summary", "")),
                severity=d.get("severity", "info"),
            )
            for d in raw
            if isinstance(d, dict)
        ]

    def _parse_hints(self, raw: list) -> List[TuningHint]:
        hints = []
        for h in raw:
            if not isinstance(h, dict):
                continue
            try:
                hints.append(
                    TuningHint(
                        target_agent=h.get("target_agent", "style"),
                        prompt=str(h.get("prompt", "")),
                        reason=str(h.get("reason", "")),
                        coverage_before=int(h.get("coverage_before", 70)),
                        coverage_after=int(h.get("coverage_after", 80)),
                    )
                )
            except (ValueError, TypeError):
                continue
        return hints

    # ── 跨轮辩论分析 ──────────────────────────────────────

    def analyze_disagreements(self, messages: List[AgentMessage]) -> str:
        """简单规则检测 Agent 之间的分歧。"""
        if len(messages) < 2:
            return ""
        # 按 (file, line) 分组，看不同 Agent 的 severity 是否矛盾
        file_opinions: dict = {}
        for msg in messages:
            for f in msg.findings:
                key = (f.file, f.line)
                if key not in file_opinions:
                    file_opinions[key] = set()
                file_opinions[key].add(f.severity)

        conflicts = []
        for key, sevs in file_opinions.items():
            if "error" in sevs and "info" in sevs:
                conflicts.append(f"{key[0]}:{key[1]} 严重程度判断不一致(error vs info)")
            elif "warning" in sevs and "info" in sevs and len(sevs) >= 3:
                conflicts.append(f"{key[0]}:{key[1]} 有多位 Agent 关注但评估不一致")

        if conflicts:
            return "；".join(conflicts[:3])
        return ""

    async def check_convergence(self, messages: List[AgentMessage], round_no: int, diff: str) -> dict:
        """检测多轮辩论是否已收敛。尝试用 LLM，失败则用规则判断。"""
        if self.llm is not None:
            try:
                return await asyncio.wait_for(
                    self._check_convergence_llm(messages, round_no, diff),
                    timeout=min(10, self.llm_timeout_seconds),
                )
            except (asyncio.TimeoutError, Exception):
                pass
        return self._check_convergence_rule(messages)

    async def _check_convergence_llm(self, messages: List[AgentMessage], round_no: int, diff: str) -> dict:
        prompt = ChatPromptTemplate.from_messages([
            ("system", "你是一个代码审查辩论的裁判。判断各 Agent 的意见是否已收敛（达成一致）。"
             "只输出 JSON：{\"converged\": true/false, \"message\": \"对当前状态的简短描述\"}"),
            ("human", "第 {round_no} 轮审查结果：\n{reports}\n\n各 Agent 的意见是否已收敛？"),
        ])
        chain = prompt | self.llm | StrOutputParser()
        raw = await chain.ainvoke({
            "round_no": round_no,
            "reports": self._format_agent_reports(messages, diff),
        })
        data = self._parse_json(raw)
        return {
            "converged": bool(data.get("converged", False)),
            "message": str(data.get("message", "裁判正在评估本轮结果。")),
        }

    def _check_convergence_rule(self, messages: List[AgentMessage]) -> dict:
        """规则降级：看各 Agent 置信度是否接近。"""
        if len(messages) < 2:
            return {"converged": False, "message": "信息不足，继续收集意见。"}
        confs = [m.confidence for m in messages]
        spread = max(confs) - min(confs)
        findings_count = sum(len(m.findings) for m in messages)
        if spread < 0.15 and findings_count < 5:
            return {"converged": True, "message": f"各 Agent 意见趋于一致（置信度差异 {spread:.0%}），可提前收敛。"}
        return {"converged": False, "message": f"各 Agent 仍存在差异（置信度差异 {spread:.0%}），继续下一轮辩论。"}

    def _unique_findings(self, messages: List[AgentMessage]) -> List[Finding]:
        unique = {}
        for message in messages:
            for finding in message.findings:
                key = (finding.file, finding.line, finding.severity, finding.title)
                unique.setdefault(key, finding)
        return list(unique.values())
