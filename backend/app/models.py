from datetime import datetime, timezone
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field

AgentId = Literal["style", "logic", "security", "judge"]
EventType = Literal["round_start", "agent_output", "judge_comment", "round_end", "review_complete"]
Severity = Literal["info", "warning", "error"]
Verdict = Literal["approve", "needs_changes", "reject"]


class ReviewRequest(BaseModel):
    title: str = Field(default="示例代码审查", max_length=120)
    repository: str = Field(default="kweaver-ai/kweaver", max_length=120)
    diff: str = Field(min_length=20)
    max_rounds: int = Field(default=3, ge=1, le=4)


class ReviewTaskResponse(BaseModel):
    task_id: str
    mode: Literal["llm", "mock"]
    message: str


class RepositoryChange(BaseModel):
    id: str
    title: str
    author: str
    url: str
    created_at: str
    source: Literal["github", "mock"]


class RepositoryChangesResponse(BaseModel):
    repository: str
    source: Literal["github", "mock"]
    changes: List[RepositoryChange]


class RepositoryDiffResponse(BaseModel):
    repository: str
    change_id: str
    source: Literal["github", "mock"]
    diff: str


class Finding(BaseModel):
    file: str
    line: int
    diff_line: Optional[int] = None
    severity: Severity
    title: str
    detail: str
    suggestion: str


class AgentMessage(BaseModel):
    agent_id: AgentId
    agent_name: str
    color: str
    round: int
    summary: str
    findings: List[Finding] = Field(default_factory=list)
    confidence: float = Field(default=0.8, ge=0, le=1)


class Dimension(BaseModel):
    name: str
    label: str
    score: int = Field(ge=0, le=100)
    summary: str
    severity: Severity = "info"


class TuningHint(BaseModel):
    target_agent: AgentId
    prompt: str
    reason: str
    coverage_before: int
    coverage_after: int


class ReviewReport(BaseModel):
    verdict: Verdict
    summary: str
    findings: List[Finding]
    tuning_hints: List[TuningHint]
    quality_score: int = Field(ge=0, le=100)
    dimensions: List[Dimension] = Field(default_factory=list)
    converged: bool = True


class DebateEvent(BaseModel):
    type: EventType
    task_id: str
    round: int
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    message: Optional[str] = None
    agent_message: Optional[AgentMessage] = None
    report: Optional[ReviewReport] = None
    meta: Dict[str, Any] = Field(default_factory=dict)
