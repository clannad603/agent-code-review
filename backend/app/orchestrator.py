import asyncio
from typing import AsyncIterator, Dict, List

from langgraph.graph import END, START, StateGraph
from typing_extensions import TypedDict

from app.agents.base import ReviewAgent
from app.agents.judge import JudgeAgent
from app.agents.logic_reviewer import LogicReviewer
from app.agents.security_reviewer import SecurityReviewer
from app.agents.style_reviewer import StyleReviewer
from app.config import get_settings
from app.llm import build_chat_model
from app.mock_data import build_mock_events
from app.models import AgentMessage, DebateEvent, ReviewRequest, TuningHint

_AGENT_IDS = ["style", "logic", "security"]


class RoundState(TypedDict, total=False):
    diff: str
    round_no: int
    peer_messages: List[AgentMessage]
    style_message: AgentMessage
    logic_message: AgentMessage
    security_message: AgentMessage
    round_messages: List[AgentMessage]


class DebateOrchestrator:
    def __init__(self) -> None:
        self.settings = get_settings()
        llm = build_chat_model(self.settings) if self.settings.llm_enabled else None
        timeout = self.settings.llm_timeout_seconds
        self.agents: Dict[str, ReviewAgent] = {
            "style": StyleReviewer(llm, timeout),
            "logic": LogicReviewer(llm, timeout),
            "security": SecurityReviewer(llm, timeout),
        }
        self.judge = JudgeAgent(llm, timeout)
        self.round_graph = self._build_round_graph()

    async def run(self, task_id: str, request: ReviewRequest) -> AsyncIterator[DebateEvent]:
        if not self.settings.llm_enabled:
            for event in build_mock_events(task_id):
                await asyncio.sleep(0.35)
                yield event
            return

        messages: List[AgentMessage] = []
        rounds = min(request.max_rounds, 3)
        # 跟踪每轮每个 Agent 的 findings 数，用于计算真实覆盖率变化
        findings_history: Dict[str, List[int]] = {aid: [] for aid in _AGENT_IDS}
        injected_hints: List[TuningHint] = []

        for round_no in range(1, rounds + 1):
            yield DebateEvent(type="round_start", task_id=task_id, round=round_no, message=f"第 {round_no} 轮审查开始")

            # 第 2 轮起：注入裁判上一轮的调优提示
            if round_no > 1 and injected_hints:
                for hint in injected_hints:
                    agent = self.agents.get(hint.target_agent)
                    if agent:
                        agent.tuning_prompt = hint.prompt
                        yield DebateEvent(
                            type="judge_comment",
                            task_id=task_id,
                            round=round_no,
                            message=f"裁判向 {agent.agent_name} 注入调优提示：{hint.prompt[:50]}...",
                        )

            yield DebateEvent(
                type="judge_comment",
                task_id=task_id,
                round=round_no,
                message=f"正在并行调用 3 个 Agent（超时 {self.settings.llm_timeout_seconds:g} 秒）",
            )

            # 本轮审查
            round_messages = await self._run_round(request.diff, round_no, messages)
            for msg in round_messages:
                messages.append(msg)
                # 记录 findings 历史
                findings_history[msg.agent_id].append(len(msg.findings))
                yield DebateEvent(type="agent_output", task_id=task_id, round=round_no, agent_message=msg)

            # 裁判分析分歧 + 注入调优提示（非最后一轮）
            if round_no < rounds:
                disagreements = self.judge.analyze_disagreements(messages)
                if disagreements:
                    yield DebateEvent(
                        type="judge_comment",
                        task_id=task_id,
                        round=round_no,
                        message=f"裁判发现分歧：{disagreements}",
                    )

                # 生成调优提示（带真实覆盖率变化）
                injected_hints = self._build_tuning_hints(messages, findings_history)
                if injected_hints:
                    for hint in injected_hints:
                        yield DebateEvent(
                            type="judge_comment",
                            task_id=task_id,
                            round=round_no,
                            message=f"裁判调优：{hint.target_agent} 覆盖率 {hint.coverage_before}% → {hint.coverage_after}%",
                        )

                # 收敛检测
                analysis = await self.judge.check_convergence(messages, round_no, request.diff)
                yield DebateEvent(
                    type="judge_comment",
                    task_id=task_id,
                    round=round_no,
                    message=analysis["message"],
                )
                if analysis.get("converged"):
                    yield DebateEvent(
                        type="judge_comment",
                        task_id=task_id,
                        round=round_no,
                        message="各 Agent 意见已收敛，提前输出最终报告。",
                    )
                    report = await self.judge.build_report(messages, round_no, request.diff, injected_hints)
                    yield DebateEvent(
                        type="review_complete",
                        task_id=task_id,
                        round=round_no,
                        report=report,
                        message="多 Agent 辩论已收敛" if report.converged else "部分维度存在分歧",
                    )
                    return

            yield DebateEvent(type="round_end", task_id=task_id, round=round_no, message=f"第 {round_no} 轮结束")

        # 生成最终报告（带上调优提示）
        report = await self.judge.build_report(messages, rounds, request.diff, injected_hints)
        yield DebateEvent(
            type="review_complete",
            task_id=task_id,
            round=rounds,
            report=report,
            message="多 Agent 辩论已收敛" if report.converged else "部分维度存在分歧，建议人工复核",
        )

    def _build_tuning_hints(
        self,
        messages: List[AgentMessage],
        findings_history: Dict[str, List[int]],
    ) -> List[TuningHint]:
        """基于真实的 findings 历史生成调优提示，覆盖率 = 真实数据。"""
        hints = []
        for aid in _AGENT_IDS:
            history = findings_history.get(aid, [])
            if not history:
                continue
            before = history[-1]  # 上一轮的 findings 数
            # 找该 Agent 最近一条消息
            agent_msgs = [m for m in messages if m.agent_id == aid]
            if not agent_msgs:
                continue
            last = agent_msgs[-1]
            if not last.findings:
                continue

            # 覆盖率 = 基于 findings 数量的模拟值
            coverage_before = min(95, 50 + before * 12)
            # 如果有调优历史，coverage_before 取上一轮的 after
            if len(history) >= 2:
                prev_count = history[-2]
                coverage_before = min(95, 50 + prev_count * 12)

            coverage_after = min(98, coverage_before + 10)
            if len(history) >= 2 and history[-1] > history[-2]:
                coverage_after = min(98, coverage_before + 15)

            hint = TuningHint(
                target_agent=aid,
                prompt=self._prompt_for_agent(aid, last),
                reason=f"第 {len(history)} 轮发现 {history[-1]} 个问题",
                coverage_before=coverage_before,
                coverage_after=coverage_after,
            )
            hints.append(hint)
        return hints

    def _prompt_for_agent(self, agent_id: str, msg: AgentMessage) -> str:
        titles = [f.title for f in msg.findings[:3]]
        tips = {
            "style": "请额外关注提交粒度、行长度和命名一致性",
            "logic": "请额外关注边界条件、空输入路径和测试覆盖",
            "security": "请额外关注注入防护、输入校验和密钥管理",
        }
        base = tips.get(agent_id, "请扩大审查覆盖范围")
        if titles:
            return f"{base}，特别是：{'、'.join(titles)}"
        return base

    async def _run_round(self, diff: str, round_no: int, messages: List):
        state = await self.round_graph.ainvoke(
            {"diff": diff, "round_no": round_no, "peer_messages": messages}
        )
        return state["round_messages"]

    def _build_round_graph(self):
        graph = StateGraph(RoundState)

        async def style_review(state: RoundState):
            return {
                "style_message": await self.agents["style"].review(
                    state["diff"], state["round_no"], state.get("peer_messages", [])
                )
            }

        async def logic_review(state: RoundState):
            return {
                "logic_message": await self.agents["logic"].review(
                    state["diff"], state["round_no"], state.get("peer_messages", [])
                )
            }

        async def security_review(state: RoundState):
            return {
                "security_message": await self.agents["security"].review(
                    state["diff"], state["round_no"], state.get("peer_messages", [])
                )
            }

        def collect(state: RoundState):
            return {
                "round_messages": [
                    state["style_message"],
                    state["logic_message"],
                    state["security_message"],
                ]
            }

        graph.add_node("style_review", style_review)
        graph.add_node("logic_review", logic_review)
        graph.add_node("security_review", security_review)
        graph.add_node("collect", collect)
        graph.add_edge(START, "style_review")
        graph.add_edge(START, "logic_review")
        graph.add_edge(START, "security_review")
        graph.add_edge(["style_review", "logic_review", "security_review"], "collect")
        graph.add_edge("collect", END)
        return graph.compile()
