import type { DebateEvent } from '../types'

const now = () => new Date().toISOString()

export const sampleDiff = `diff --git a/api/search.py b/api/search.py
@@ -8,11 +8,18 @@ def search_documents(request):
-    query = request.args.get("q")
-    sql = "select * from docs where title like '%" + query + "%'"
-    rows = db.execute(sql)
+    query = request.args.get("q", "")
+    rows = db.execute(
+        "select * from docs where title like :query",
+        {"query": \`%\${query}%\`},
+    )
     return {"items": rows}`

export function mockEvents(taskId: string): DebateEvent[] {
  return [
    { type: 'round_start', task_id: taskId, round: 1, timestamp: now(), message: '第 1 轮独立审查开始', meta: {} },
    {
      type: 'agent_output',
      task_id: taskId,
      round: 1,
      timestamp: now(),
      meta: {},
      agent_message: {
        agent_id: 'style',
        agent_name: '风格审查 Agent',
        color: '#D4A574',
        round: 1,
        summary: '命名和结构清晰，但输入解析与查询执行耦合，可读性仍有提升空间。',
        confidence: 0.72,
        findings: [
          { file: 'api/search.py', line: 8, diff_line: 6, severity: 'info', title: '参数处理可读性不足', detail: '默认值处理隐藏在查询路径里。', suggestion: '抽出 parse_query 并补充长度约束。' },
        ],
      },
    },
    {
      type: 'agent_output',
      task_id: taskId,
      round: 1,
      timestamp: now(),
      meta: {},
      agent_message: {
        agent_id: 'logic',
        agent_name: '逻辑审查 Agent',
        color: '#7EC8E3',
        round: 1,
        summary: '空查询会触发宽泛匹配，可能带来非预期结果和性能压力。',
        confidence: 0.84,
        findings: [
          { file: 'api/search.py', line: 8, diff_line: 6, severity: 'warning', title: '空查询未短路', detail: '空字符串会匹配大部分记录。', suggestion: '为空输入直接返回空结果或默认推荐。' },
        ],
      },
    },
    {
      type: 'agent_output',
      task_id: taskId,
      round: 1,
      timestamp: now(),
      meta: {},
      agent_message: {
        agent_id: 'security',
        agent_name: '安全审查 Agent',
        color: '#5B8C5A',
        round: 1,
        summary: '参数化查询消除了直接注入风险，但还需要资源消耗约束。',
        confidence: 0.88,
        findings: [
          { file: 'api/search.py', line: 10, diff_line: 9, severity: 'warning', title: '输入缺少长度限制', detail: '超长查询可能造成数据库压力。', suggestion: '限制 query 长度并增加异常请求日志。' },
        ],
      },
    },
    { type: 'judge_comment', task_id: taskId, round: 1, timestamp: now(), message: '裁判识别到安全与逻辑意见存在交集，触发交叉辩论。', meta: {} },
    { type: 'round_start', task_id: taskId, round: 2, timestamp: now(), message: '第 2 轮交叉辩论开始', meta: {} },
    {
      type: 'agent_output',
      task_id: taskId,
      round: 2,
      timestamp: now(),
      meta: {},
      agent_message: {
        agent_id: 'logic',
        agent_name: '逻辑审查 Agent',
        color: '#7EC8E3',
        round: 2,
        summary: '补充索引策略风险：前缀通配 LIKE 可能无法命中普通索引。',
        confidence: 0.86,
        findings: [
          { file: 'api/search.py', line: 9, diff_line: 8, severity: 'info', title: '缺少查询策略说明', detail: 'LIKE 前缀通配可能导致全表扫描。', suggestion: '评估全文索引或限制前缀匹配。' },
        ],
      },
    },
    { type: 'judge_comment', task_id: taskId, round: 2, timestamp: now(), message: '裁判向安全 Agent 注入资源耗尽检查提示，覆盖率从 68 提升到 86。', meta: {} },
    {
      type: 'review_complete',
      task_id: taskId,
      round: 2,
      timestamp: now(),
      message: '审查完成',
      meta: {},
      report: {
        verdict: 'needs_changes',
        summary: '变更修复了核心 SQL 注入问题，但仍需补充空查询短路、长度限制和索引策略说明。',
        quality_score: 86,
        converged: true,
        dimensions: [
          { name: 'security', label: '安全性', score: 88, summary: 'SQL 注入已修复，建议补充长度限制', severity: 'info' },
          { name: 'maintainability', label: '可维护性', score: 80, summary: '代码结构清晰，可微调', severity: 'info' },
          { name: 'reliability', label: '可靠性', score: 75, summary: '建议补充空查询短路', severity: 'warning' },
          { name: 'readability', label: '可读性', score: 82, summary: '命名规范，逻辑清晰', severity: 'info' },
        ],
        findings: [
          { file: 'api/search.py', line: 8, diff_line: 6, severity: 'warning', title: '空查询未短路', detail: '空字符串会匹配大部分记录。', suggestion: '为空输入直接返回空结果或默认推荐。' },
          { file: 'api/search.py', line: 10, diff_line: 9, severity: 'warning', title: '输入缺少长度限制', detail: '超长查询可能造成数据库压力。', suggestion: '限制 query 长度并增加异常请求日志。' },
          { file: 'api/search.py', line: 9, diff_line: 8, severity: 'info', title: '缺少查询策略说明', detail: 'LIKE 前缀通配可能导致全表扫描。', suggestion: '评估全文索引或限制前缀匹配。' },
        ],
        tuning_hints: [
          {
            target_agent: 'security',
            prompt: '本轮重点检查所有外部参数入口，包括间接数据流和长度约束。',
            reason: '安全 Agent 首轮只覆盖注入风险，遗漏资源耗尽类风险。',
            coverage_before: 68,
            coverage_after: 86,
          },
        ],
      },
    },
  ]
}
