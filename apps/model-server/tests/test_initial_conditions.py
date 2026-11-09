import unittest
import json

from sql_engine.contracts import SqlOptimizationRequest
from sql_engine.model_manager import ModelUnavailableError
from sql_engine.optimization_engine import QwenSqlOptimizationEngine


class InitialConditionModel:
    def __init__(self, output):
        self.output = output
        self.prompts = []

    def infer(self, task, prompt, max_tokens, num_candidates=1):
        self.prompts.append(prompt)
        return self.output, "Qwen/Qwen2.5-Coder-3B-Instruct"


class InitialConditionTests(unittest.TestCase):
    def test_structured_json_output_preserves_ddl_parameters_and_verification(self):
        original = "SELECT id, tenant_id, order_time, amount FROM order_detail WHERE tenant_id = ? ORDER BY order_time DESC"
        model_output = {
            "status": "SUCCESS",
            "analysis": {
                "problem": "执行计划显示 tenant_id 过滤未命中联合索引。",
                "evidence": ["possible_keys 为空", "rows_examined 较高"],
            },
            "recommendation": {
                "action": "INDEX_RECOMMENDATION",
                "summary": "为租户和时间建立联合索引。",
                "reason": "过滤列 tenant_id 位于联合索引前缀，排序列 order_time 可继续用于范围扫描。",
                "confidence": 0.84,
            },
            "artifacts": {
                "candidateSql": original,
                "indexDdls": [
                    "CREATE INDEX idx_order_detail_tenant_time ON order_detail (tenant_id, order_time);"
                ],
                "requiredParameters": [],
            },
            "verification": {
                "checks": ["执行 EXPLAIN，确认 key 命中 idx_order_detail_tenant_time。"],
                "expectedSignals": ["rows_examined 下降"],
            },
            "risks": ["需要结合真实数据分布复核选择性。"],
            "assumptions": ["查询仍按 order_time 降序返回。"],
            "warnings": ["未执行 DDL，仅返回候选建议。"],
        }
        model = InitialConditionModel("```json\n" + json.dumps(model_output, ensure_ascii=False) + "\n```")
        request = SqlOptimizationRequest(
            request_id="structured-json-1",
            sql=original,
            schema_ddl="CREATE TABLE order_detail (id BIGINT, tenant_id BIGINT, order_time DATETIME, amount DECIMAL);",
            optimization_context={
                "allowedActions": ["ADD_INDEX"],
                "expectedOptimization": {"type": "INDEX_RECOMMENDATION"},
            },
        )

        response = QwenSqlOptimizationEngine(model).optimize(request)

        self.assertIn("CREATE INDEX idx_order_detail_tenant_time", response.index_suggestion)
        self.assertEqual([], response.required_params)
        self.assertIn("EXPLAIN", response.reasoning)
        self.assertTrue(any("未执行 DDL" in warning for warning in response.warnings))
        payload = json.loads(model.prompts[0].split("输入 JSON：\n", 1)[1].split("\n输出要求：", 1)[0])
        self.assertEqual(["INDEX_RECOMMENDATION"], payload["task"]["allowedActions"])

    def test_generic_protocol_preserves_sql_and_snake_case_parameters(self):
        original = "SELECT id FROM orders WHERE total > ? ORDER BY id DESC LIMIT 20"
        candidate = "SELECT id FROM orders WHERE total >= ? ORDER BY id DESC LIMIT 20"
        output = json.dumps({
            "analysis": {"problem": "需要结合实际过滤条件及执行计划评估。"},
            "recommendation": {
                "action": "SQL_REWRITE", "summary": "该改写需要业务确认边界值。", "confidence": 0,
            },
            "artifacts": {
                "candidate_sql": candidate,
                "index_ddls": ["CREATE INDEX idx_total ON orders (total);"],
                "required_parameters": ["min_total"],
            },
            "verification": {"expected_signals": ["比较边界值结果集"]},
        }, ensure_ascii=False)
        for context in ({}, {"allowedActions": ["SQL_REWRITE"], "businessGoal": "按金额查询订单"}):
            with self.subTest(context=context):
                model = InitialConditionModel(output)
                response = QwenSqlOptimizationEngine(model).optimize(SqlOptimizationRequest(
                    request_id="generic-json", sql=original,
                    schema_ddl="CREATE TABLE orders (id BIGINT, total DECIMAL, KEY idx_total (total));",
                    explain='{"access_type":"ALL","possible_keys":["idx_total"],"key":null}',
                    evidence=[{"diagnosisCode": "FULL_SCAN"}],
                    optimization_context=context,
                ))
                self.assertEqual(candidate, response.candidate_sql)
                self.assertEqual(["min_total"], response.required_params)
                self.assertIn("CREATE INDEX idx_total", response.index_suggestion)
                self.assertEqual("SQL_REWRITE", response.optimization_type)
                self.assertEqual(0, response.confidence)
                self.assertEqual(1, len(model.prompts))
                payload = json.loads(model.prompts[0].split("输入 JSON：\n", 1)[1].split("\n输出要求：", 1)[0])
                self.assertEqual(original, payload["query"]["originalSql"])
                self.assertEqual("mysql", payload["task"]["dialect"])
                self.assertIn("CREATE TABLE orders", payload["schema"]["ddl"])
                self.assertEqual("FULL_SCAN", payload["evidence"]["rules"][0]["diagnosisCode"])
                self.assertIsInstance(payload["evidence"]["explain"], dict)
                self.assertEqual("ALL", payload["evidence"]["explain"]["access_type"])
                self.assertEqual(["idx_total"], payload["schema"].get("existingIndexNames", []))
                self.assertEqual([], payload["evidence"]["planFacts"]["actualUsedIndexes"])
                self.assertEqual(["ALL"], payload["evidence"]["planFacts"]["accessTypes"])

    def test_semantic_violation_is_returned_as_warning(self):
        original = "SELECT id, status FROM payment_order ORDER BY created_at DESC LIMIT 100000, 50"
        model = InitialConditionModel(
            "ANALYSIS: 深分页需要跳过大量索引记录，扫描成本随页码增加。\n"
            "RECOMMENDATION: 使用 last_created_at 和 last_id 游标参数替换 OFFSET 分页。\n"
            "ACTION: KEYSET_REWRITE_REQUIRES_PARAMS\n"
            "INDEX: NONE\n"
            "SQL: SELECT id, status FROM payment_order ORDER BY created_at DESC, id DESC LIMIT 50"
        )
        request = SqlOptimizationRequest(
            request_id="seed-warning",
            sql=original,
            schema_ddl="CREATE TABLE payment_order (id BIGINT, status VARCHAR(32), created_at DATETIME);",
            optimization_context={
                "allowedActions": ["KEYSET_PAGINATION"],
                "requiredColumns": ["id", "status"],
                "requiredOrdering": ["created_at DESC", "id DESC"],
                "pagination": {
                    "mode": "OFFSET",
                    "limit": 50,
                    "offset": 100000,
                    "cursorColumns": ["created_at", "id"],
                    "cursorParams": ["last_created_at", "last_id"],
                },
                "expectedOptimization": {"type": "KEYSET_REWRITE_REQUIRES_PARAMS"},
            },
        )

        response = QwenSqlOptimizationEngine(model).optimize(request)

        self.assertIn("ORDER BY created_at DESC, id DESC", response.candidate_sql)
        self.assertIn("候选 SQL 缺少游标比较条件", response.warnings)

    def test_write_candidate_is_still_rejected(self):
        model = InitialConditionModel(
            "ANALYSIS: 需要检查查询性能并保留安全边界。\n"
            "RECOMMENDATION: 该候选不是只读查询，应拒绝。\n"
            "ACTION: PROJECTION\n"
            "INDEX: NONE\n"
            "SQL: UPDATE payment_order SET status = 'PAID'"
        )
        request = SqlOptimizationRequest(
            request_id="seed-write",
            sql="SELECT * FROM payment_order LIMIT 50",
            schema_ddl="CREATE TABLE payment_order (id BIGINT, status VARCHAR(32));",
            optimization_context={"allowedActions": ["PROJECTION"], "expectedOptimization": {"type": "PROJECTION"}},
        )

        with self.assertRaises(ModelUnavailableError):
            QwenSqlOptimizationEngine(model).optimize(request)

    def test_index_action_requires_explicit_index_and_allows_same_sql(self):
        original = "SELECT id, tenant_id, order_time, amount FROM order_detail WHERE tenant_id = ? AND order_time >= ? ORDER BY order_time DESC"
        model = InitialConditionModel(
            "ANALYSIS: 租户过滤没有进入联合索引，当前计划发生全表扫描。\n"
            "RECOMMENDATION: 建议增加租户和时间联合索引。\n"
            "ACTION: INDEX_RECOMMENDATION\n"
            "INDEX: CREATE INDEX idx_order_detail_tenant_time ON order_detail (tenant_id, order_time)\n"
            "SQL: " + original
        )
        request = SqlOptimizationRequest(
            request_id="seed-1",
            sql=original,
            schema_ddl="CREATE TABLE order_detail (id BIGINT, tenant_id BIGINT, order_time DATETIME, amount DECIMAL, KEY idx_order_time(order_time));",
            optimization_context={
                "allowedActions": ["ADD_INDEX"],
                "requiredColumns": ["id", "tenant_id", "order_time", "amount"],
                "expectedOptimization": {"type": "INDEX_RECOMMENDATION"}
            },
        )
        response = QwenSqlOptimizationEngine(model).optimize(request)
        self.assertEqual("INDEX_RECOMMENDATION", response.optimization_type)
        self.assertEqual(original, response.candidate_sql)
        self.assertIn("idx_order_detail_tenant_time", response.index_suggestion)

    def test_projection_action_rejects_select_star(self):
        original = "SELECT * FROM order_status WHERE tenant_id = ? ORDER BY updated_at DESC LIMIT 50"
        model = InitialConditionModel(
            "ANALYSIS: 查询只需要四个业务字段，SELECT * 会读取无关列。\n"
            "RECOMMENDATION: 仅返回业务需要的字段以减少回表和网络传输。\n"
            "ACTION: PROJECTION\n"
            "INDEX: NONE\n"
            "SQL: SELECT id, tenant_id, status, updated_at FROM order_status WHERE tenant_id = ? ORDER BY updated_at DESC LIMIT 50"
        )
        request = SqlOptimizationRequest(
            request_id="seed-2",
            sql=original,
            schema_ddl="CREATE TABLE order_status (id BIGINT, tenant_id BIGINT, status VARCHAR(32), updated_at DATETIME, remark VARCHAR(512));",
            optimization_context={
                "allowedActions": ["PROJECTION"],
                "requiredColumns": ["id", "tenant_id", "status", "updated_at"],
                "forbiddenChanges": ["ADD_INDEX"],
                "expectedOptimization": {"type": "PROJECTION"}
            },
        )
        response = QwenSqlOptimizationEngine(model).optimize(request)
        self.assertEqual("PROJECTION", response.optimization_type)
        self.assertNotIn("SELECT *", response.candidate_sql.upper())
        self.assertEqual(
            "SELECT id, tenant_id, status, updated_at FROM order_status WHERE tenant_id = ? ORDER BY updated_at DESC LIMIT 50",
            response.candidate_sql,
        )

    def test_keyset_action_requires_cursor_predicate_and_params(self):
        original = "SELECT id, status FROM payment_order ORDER BY created_at DESC LIMIT 100000, 50"
        candidate = "SELECT id, status FROM payment_order WHERE (created_at, id) < (?, ?) ORDER BY created_at DESC, id DESC LIMIT 50"
        model = InitialConditionModel(
            "ANALYSIS: 深分页需要跳过大量索引记录，扫描成本随页码增加。\n"
            "RECOMMENDATION: 使用 last_created_at 和 last_id 游标参数替换 OFFSET 分页。\n"
            "ACTION: KEYSET_REWRITE_REQUIRES_PARAMS\n"
            "INDEX: NONE\n"
            "SQL: " + candidate
        )
        request = SqlOptimizationRequest(
            request_id="seed-3",
            sql=original,
            schema_ddl="CREATE TABLE payment_order (id BIGINT PRIMARY KEY, status VARCHAR(32), created_at DATETIME, KEY idx_payment_created_id(created_at DESC, id DESC));",
            optimization_context={
                "allowedActions": ["KEYSET_PAGINATION"],
                "requiredColumns": ["id", "status"],
                "requiredOrdering": ["created_at DESC", "id DESC"],
                "pagination": {
                    "mode": "OFFSET",
                    "limit": 50,
                    "offset": 100000,
                    "allowKeysetRewrite": True,
                    "cursorColumns": ["created_at", "id"],
                    "cursorParams": ["last_created_at", "last_id"],
                },
                "expectedOptimization": {"type": "KEYSET_REWRITE_REQUIRES_PARAMS"}
            },
        )
        response = QwenSqlOptimizationEngine(model).optimize(request)
        self.assertEqual("KEYSET_REWRITE_REQUIRES_PARAMS", response.optimization_type)
        self.assertIn("(created_at, id) < (?, ?)", response.candidate_sql)
        self.assertIn("last_created_at", response.required_params)
        self.assertIn("last_id", response.required_params)


if __name__ == "__main__":
    unittest.main()
