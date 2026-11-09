import unittest

from sql_engine.model_manager import ModelUnavailableError
from sql_engine.optimization_engine import QwenSqlOptimizationEngine
from sql_engine.contracts import SqlOptimizationRequest


class FakeModel:
    def __init__(self, output="ANALYSIS: 查询结构简单。\nRECOMMENDATION: 保持查询不变，待补充执行计划后复核。\nSQL: SELECT id FROM orders;"):
        self.output = output
        self.prompt = ""
        self.prompts = []

    def infer(self, task, prompt, max_tokens, num_candidates=1):
        self.prompt = prompt
        self.prompts.append(prompt)
        return self.output, "Qwen/Qwen2.5-Coder-3B-Instruct"


class SequenceModel:
    def __init__(self, outputs):
        self.outputs = iter(outputs)
        self.prompts = []
        self.candidate_counts = []

    def infer(self, task, prompt, max_tokens, num_candidates=1):
        self.prompts.append(prompt)
        self.candidate_counts.append(num_candidates)
        output = next(self.outputs)
        if isinstance(output, Exception):
            raise output
        return output, "Qwen/Qwen2.5-Coder-3B-Instruct"


class MigrationTests(unittest.TestCase):
    def test_request_identity_and_evidence_are_preserved(self):
        model = FakeModel()
        response = QwenSqlOptimizationEngine(model).optimize(SqlOptimizationRequest(
            request_id="exec-1",
            sql="SELECT * FROM orders;",
            schema_ddl="CREATE TABLE orders (id INT, total DECIMAL);",
            explain='{"access_type":"ALL","rows_examined_per_scan":1000}',
            evidence=[{"diagnosisCode": "FULL_SCAN", "level": "HIGH"}],
        ))
        self.assertEqual("exec-1", response.request_id)
        self.assertEqual("SUCCESS", response.model_status)
        self.assertIn("FULL_SCAN", model.prompts[0])
        self.assertEqual("SELECT id FROM orders;", response.candidate_sql)

    def test_semantic_change_preserves_candidate_and_advice(self):
        original = "SELECT id FROM orders ORDER BY id DESC LIMIT 20"
        qwen_output = (
            "ANALYSIS: 当前查询按主键倒序返回 20 条记录。\n"
            "RECOMMENDATION: 暂无执行计划证明可以安全改写，先保留原查询并观察真实执行计划。\n"
            "SQL: SELECT id FROM orders LIMIT 20;"
        )
        model = FakeModel(qwen_output)

        response = QwenSqlOptimizationEngine(model).optimize(SqlOptimizationRequest(
            request_id="exec-advice", sql=original, dialect="mysql"
        ))

        self.assertEqual("SELECT id FROM orders LIMIT 20;", response.candidate_sql)
        self.assertEqual("SUCCESS", response.model_status)
        self.assertIn("当前查询按主键倒序", response.reasoning)
        self.assertIn("保留原查询", response.reasoning)
        self.assertIn("RECOMMENDATION", model.prompts[0])
        self.assertTrue(any("语义差异" in warning for warning in response.warnings))

    def test_write_candidate_is_rejected(self):
        model = FakeModel(
            "ANALYSIS: 当前样本要求只读查询。\n"
            "RECOMMENDATION: 需要索引调整时应单独提交审核，不要在查询候选中执行 DDL。\n"
            "SQL: ALTER TABLE orders ADD INDEX idx_total(total);"
        )
        response = QwenSqlOptimizationEngine(model).optimize(SqlOptimizationRequest(
            request_id="exec-2", sql="SELECT * FROM orders;"
        ))

        self.assertEqual("SELECT * FROM orders;", response.candidate_sql)
        self.assertEqual("SUCCESS_NO_CHANGE", response.model_status)
        self.assertIn("未采用", response.summary)
        self.assertIn("单独提交审核", response.reasoning)

    def test_retries_once_with_validation_feedback_for_invalid_candidate(self):
        model = SequenceModel([
            "not sql",
            "ANALYSIS: 查询只包含一张表。\n"
            "RECOMMENDATION: 在没有执行计划时保持 SQL 不变。\n"
            "SQL: SELECT id FROM orders;",
        ])

        response = QwenSqlOptimizationEngine(model).optimize(SqlOptimizationRequest(
            request_id="exec-3", sql="SELECT id FROM orders;"
        ))

        self.assertEqual("SELECT id FROM orders;", response.candidate_sql)
        self.assertEqual(2, len(model.prompts))
        self.assertEqual([1, 1], model.candidate_counts)
        self.assertIn("Validation feedback", model.prompts[1])
        self.assertIn("RECOMMENDATION", model.prompts[1])

    def test_preserves_qwen_advice_when_candidate_changes_required_ordering(self):
        original = "SELECT id FROM orders ORDER BY id DESC"
        model = SequenceModel([
            "ANALYSIS: 原查询按 id 降序排列。\n"
            "RECOMMENDATION: 缺少真实执行计划，先保留原 SQL 并评估排序索引。\n"
            "SQL: SELECT id FROM orders;",
        ])

        response = QwenSqlOptimizationEngine(model).optimize(SqlOptimizationRequest(
            request_id="exec-4", sql=original
        ))

        self.assertEqual("SELECT id FROM orders;", response.candidate_sql)
        self.assertEqual("SUCCESS", response.model_status)
        self.assertEqual([1], model.candidate_counts)
        self.assertIn("先保留原 SQL", response.reasoning)
        self.assertTrue(any("语义差异" in warning for warning in response.warnings))

    def test_empty_model_output_is_not_reported_as_a_qwen_recommendation(self):
        model = SequenceModel([
            ModelUnavailableError("模型返回空结果", code="empty_model_output", stage="inference"),
            ModelUnavailableError("模型返回空结果", code="empty_model_output", stage="inference"),
        ])

        with self.assertRaises(ModelUnavailableError):
            QwenSqlOptimizationEngine(model).optimize(SqlOptimizationRequest(
                request_id="exec-5", sql="SELECT id FROM orders;"
            ))

        self.assertEqual(2, len(model.prompts))
        self.assertEqual([1, 1], model.candidate_counts)

    def test_invalid_advice_is_preserved_with_a_warning(self):
        for analysis, recommendation in [
            ("2", "2"),
            ("The query is slow.", "Create an index."),
            ("哈哈哈哈哈哈", "哈哈哈哈哈哈"),
        ]:
            with self.subTest(analysis=analysis):
                output = f"ANALYSIS: {analysis}\nRECOMMENDATION: {recommendation}\nSQL: SELECT id FROM orders;"
                model = SequenceModel([output, output])
                response = QwenSqlOptimizationEngine(model).optimize(SqlOptimizationRequest(
                    request_id="invalid-advice", sql="SELECT id FROM orders;"
                ))
                self.assertIn(analysis, response.reasoning)
                self.assertTrue(any("缺少完整" in warning for warning in response.warnings))
                self.assertEqual(1, len(model.prompts))

    def test_keeps_original_sql_when_qwen_advice_is_valid_but_sql_section_is_missing(self):
        model = FakeModel("ANALYSIS: 查询需要结合执行计划复核。\nRECOMMENDATION: 接入真实数据库后复核索引和执行计划。")
        response = QwenSqlOptimizationEngine(model).optimize(SqlOptimizationRequest(
            request_id="missing-sql-section", sql="SELECT id FROM orders;"
        ))
        self.assertEqual("SELECT id FROM orders;", response.candidate_sql)
        self.assertIn("SQL 段", " ".join(response.warnings))

    def test_factual_conflict_is_warned_without_retrying_or_replacing_advice(self):
        model = SequenceModel([
            "ANALYSIS: 执行计划显示全表扫描，导致查询效率低下。\n"
            "RECOMMENDATION: 添加索引 idx_tenant_order_time，确保查询使用索引。\n"
            "SQL: SELECT id FROM orders WHERE tenant_id = ?;",
            "ANALYSIS: 样本使用范围扫描，已命中 idx_tenant_order_time 索引。\n"
            "RECOMMENDATION: 保留现有查询和索引，接入真实数据库后复核执行计划。\n"
            "SQL: SELECT id FROM orders WHERE tenant_id = ?;",
        ])
        response = QwenSqlOptimizationEngine(model).optimize(SqlOptimizationRequest(
            request_id="grounded-range", sql="SELECT id FROM orders WHERE tenant_id = ?",
            schema_ddl="CREATE TABLE orders (id BIGINT PRIMARY KEY, tenant_id BIGINT, order_time DATETIME, KEY idx_tenant_order_time(tenant_id, order_time));",
            explain='{"access_type":"range","key":"idx_tenant_order_time","using_filesort":false}',
        ))
        self.assertEqual(1, len(model.prompts))
        self.assertIn("全表扫描", response.reasoning)
        self.assertIn("已存在索引", model.prompts[0])
        self.assertTrue(any("全表扫描" in warning for warning in response.warnings))
        self.assertTrue(any("重复" in warning for warning in response.warnings))

    def test_keeps_generic_qwen_advice_with_a_manual_review_warning(self):
        model = SequenceModel([
            "ANALYSIS: 样本存在全表扫描，查询性能需要评估。\n"
            "RECOMMENDATION: 优化查询性能。\nSQL: SELECT id FROM orders;",
            "ANALYSIS: 样本存在全表扫描，查询性能需要评估。\n"
            "RECOMMENDATION: 补充真实执行计划及字段基数后，评估 id 索引是否适用。\nSQL: SELECT id FROM orders;",
        ])
        response = QwenSqlOptimizationEngine(model).optimize(SqlOptimizationRequest(
            request_id="specific-advice", sql="SELECT id FROM orders;",
            schema_ddl="CREATE TABLE orders(id BIGINT);", explain='{"access_type":"ALL"}',
        ))
        self.assertEqual(1, len(model.prompts))
        self.assertIn("优化查询性能", response.reasoning)
        self.assertTrue(any("较为笼统" in warning for warning in response.warnings))


if __name__ == "__main__":
    unittest.main()
