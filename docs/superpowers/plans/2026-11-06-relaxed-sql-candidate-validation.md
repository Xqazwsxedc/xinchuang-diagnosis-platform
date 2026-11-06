# 放宽 SQL 候选语义校验实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** 让通过只读和单语句安全校验的模型候选直接返回，把业务语义不匹配降级为 warnings。

**Architecture:** 在 `QwenSqlOptimizationEngine._optimize_with_context` 中分离硬校验和语义校验。`rank_candidates` 继续负责只读、解析和单语句安全校验；`_context_violations`、建议完整性和规则事实问题进入 warnings，不再触发重试失败。Java 编排器沿用现有成功响应保存逻辑。

**Tech Stack:** Python 3、`sqlglot`、`unittest`、BentoML contract。

## Global Constraints

- 保留只读、单语句、可解析和危险关键字校验。
- 业务语义问题写入 `warnings`，不自动执行候选 SQL。
- 测试保持简单，只验证返回和危险候选拒绝。

---

### Task 1: 调整上下文优化校验结果

**Files:**
- Modify: `apps/model-server/sql_engine/optimization_engine.py:228-305`
- Test: `apps/model-server/tests/test_initial_conditions.py`

- [ ] **Step 1: 写失败测试**

新增一个合法只读但缺少游标条件的候选，断言仍返回候选并在 `warnings` 中包含游标校验提示；新增一个 `UPDATE` 候选，断言仍抛出 `ModelUnavailableError`。

- [ ] **Step 2: 运行测试确认失败**

运行：`$env:PYTHONPATH='apps/model-server'; python -m unittest discover -s apps/model-server/tests -p 'test_initial_conditions.py'`

预期：新增语义放宽测试失败，现有安全校验测试保持通过。

- [ ] **Step 3: 最小实现**

将上下文优化循环中的 `advice_issues` 拆成 `hard_issues` 和 `semantic_warnings`。只在候选无法通过 `rank_candidates` 时抛出 `invalid_model_response`；将 `_advice_valid`、`facts.violations` 和 `_context_violations` 的结果合并到响应 `warnings`。保留一次重试只用于硬校验失败产生的候选解析/只读问题。

- [ ] **Step 4: 运行测试确认通过**

运行同一条 unittest 命令，预期全部通过。

- [ ] **Step 5: 运行相关回归测试**

运行：`$env:PYTHONPATH='apps/model-server'; python -m unittest discover -s apps/model-server/tests -p 'test_*.py'`

预期：模型服务契约、候选排序和旧版优化测试全部通过。

- [ ] **Step 6: 提交**

```bash
git add apps/model-server/sql_engine/optimization_engine.py apps/model-server/tests/test_initial_conditions.py
git commit -m "feat: return safe SQL candidates with semantic warnings"
```
