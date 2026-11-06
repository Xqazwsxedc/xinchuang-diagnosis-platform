# SQL 优化候选校验放宽设计

日期：2026-11-06

## 目标

模型生成的候选 SQL 即使没有完全满足业务语义约束，也应返回给前端供人工查看；当前的严格语义校验只记录问题，不再把整个模型结果降级为 `FALLBACK_VALIDATION`。

## 设计

保留三类硬校验：

- 必须是单条 SQL；
- 必须能被 `sqlglot` 解析；
- 必须是只读语句，拒绝 `INSERT`、`UPDATE`、`DELETE`、`ALTER`、`DROP`、`CREATE` 等写操作或 DDL。

放宽业务语义校验：

- 原 SQL 结构是否保持；
- 输出列、过滤条件、排序和 LIMIT 是否保持；
- Keyset 游标条件和游标参数是否完整；
- 索引优化是否返回预期 `CREATE INDEX`；
- 业务初始条件是否完全满足。

上述语义问题写入响应 `warnings` 和 `validation`，但不再抛出 `invalid_model_response`。`candidateSql` 只要通过硬校验就返回。若候选未通过硬校验，继续返回 `FALLBACK_VALIDATION`，避免把危险语句展示为可用候选。

## 数据流

`QwenSqlOptimizationEngine` 解析候选并执行硬校验后，保留候选；将 `_context_violations` 的结果合并到 warnings。Java 编排器收到成功响应后保存 `candidate_sql`、`index_suggestion` 和 warnings；只有模型不可用或候选违反硬校验时才降级。

## 测试

新增测试覆盖：

1. 投影候选缺少业务字段时仍返回候选并包含 warning；
2. Keyset 候选缺少游标比较条件时仍返回候选并包含 warning；
3. 索引候选缺少预期索引时仍返回候选并包含 warning；
4. `UPDATE`、`ALTER` 或多语句候选仍被拒绝。
