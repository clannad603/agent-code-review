from app.agents.base import ReviewAgent
from app.models import Finding


class SecurityReviewer(ReviewAgent):
    agent_id = "security"
    agent_name = "安全审查 Agent"
    color = "#5B8C5A"

    def __init__(self, llm=None, llm_timeout_seconds: float = 8.0) -> None:
        super().__init__("关注注入风险、敏感数据、权限校验和依赖风险。", llm, llm_timeout_seconds)

    def _fallback_summary(self, diff: str, peer_messages):
        if peer_messages:
            return "结合同行意见复核外部输入、凭证泄漏、命令执行和查询拼接风险。"
        return "规则检查聚焦注入、敏感信息、权限校验和不安全执行路径。"

    def _fallback_findings(self, diff: str):
        findings = []
        lowered = diff.lower()
        if " + " in diff and "select" in lowered:
            findings.append(
                self._finding_at(
                    diff,
                    "疑似 SQL 拼接",
                    "diff 中出现 SQL 与字符串拼接模式。",
                    "使用参数化查询并限制输入长度。",
                    "error",
                    "select",
                    "sql",
                )
            )
        if any(token in lowered for token in ("api_key", "secret", "password", "token=")):
            findings.append(
                self._finding_at(
                    diff,
                    "疑似敏感信息变更",
                    "diff 中出现密钥、密码或 token 相关字段。",
                    "确认没有硬编码凭证，并改用环境变量或密钥管理服务。",
                    "error",
                    "api_key",
                    "secret",
                    "password",
                    "token=",
                )
            )
        if any(token in lowered for token in ("eval(", "exec(", "shell=true", "subprocess")):
            findings.append(
                self._finding_at(
                    diff,
                    "疑似不安全执行路径",
                    "diff 中出现动态执行或 shell 调用相关模式。",
                    "避免执行未可信输入，必要时使用白名单和参数数组。",
                    "warning",
                    "eval(",
                    "exec(",
                    "shell=true",
                    "subprocess",
                )
            )
        if any(token in lowered for token in ("request.args", "request.json", "request.form")) and "limit" not in lowered:
            findings.append(
                self._finding_at(
                    diff,
                    "外部输入缺少约束",
                    "检测到请求输入读取，但未看到明显长度或数量限制。",
                    "为外部输入增加长度、格式和速率限制。",
                    "warning",
                    "request.args",
                    "request.json",
                    "request.form",
                )
            )
        return findings
