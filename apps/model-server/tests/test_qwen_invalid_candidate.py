import unittest

from sql_engine.contracts import SqlOptimizationRequest
from sql_engine.model_manager import ModelUnavailableError
from sql_engine.optimization_engine import QwenSqlOptimizationEngine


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


class InvalidCandidateTests(unittest.TestCase):
    def test_safety_rejection_and_semantic_warnings_preserve_qwen_advice(self):
        cases = [
            (
                "SELECT * FROM order_detail WHERE tenant_id = ? AND order_time >= ? ORDER BY order_time DESC",
                [
                    "ALTER TABLE order_detail ADD INDEX idx_tenant_order_time(tenant_id, order_time);",
                    "SELECT id, tenant_id, order_time FROM order_detail WHERE tenant_id = ? AND order_time >= ? ORDER BY order_time DESC;",
                    "UPDATE order_detail SET amount = 0;",
                ],
            ),
            (
                "SELECT id, tenant_id, order_time FROM order_detail WHERE tenant_id = ? AND order_time >= ? ORDER BY order_time DESC LIMIT 50",
                [
                    "SELECT id, tenant_id, order_time FROM order_detail WHERE tenant_id = ? AND order_time >= ? LIMIT 50;",
                    "SELECT id, tenant_id, order_time FROM order_detail WHERE tenant_id = ? AND order_time >= ? ORDER BY order_time DESC LIMIT 500;",
                    "SELECT id, tenant_id, order_time FROM order_detail WHERE tenant_id = ? AND order_time >= ? ORDER BY order_time DESC LIMIT 500;",
                ],
            ),
            (
                "SELECT id, status FROM payment_order ORDER BY created_at DESC LIMIT 100000, 50",
                [
                    "SELECT id, status FROM payment_order ORDER BY created_at DESC LIMIT 10000, 5;",
                    "SELECT id, status FROM payment_order LIMIT 100000, 50;",
                    "SELECT id, status FROM payment_order ORDER BY created_at DESC LIMIT 10000, 5;",
                ],
            ),
        ]

        for index, (original, outputs) in enumerate(cases):
            with self.subTest(sample=index):
                model = SequenceModel([
                    "ANALYSIS: 这条 SQL 需要结合执行计划判断是否能安全改写。\n"
                    "RECOMMENDATION: 该候选改变了查询语义，保留原 SQL 并按规则证据人工评估。\n"
                    f"SQL: {outputs[0]}"
                ])
                response = QwenSqlOptimizationEngine(model).optimize(SqlOptimizationRequest(
                    request_id=f"exec-invalid-candidate-{index}", sql=original, dialect="mysql"
                ))

                if index == 0:
                    self.assertEqual(original, response.candidate_sql)
                    self.assertEqual("SUCCESS_NO_CHANGE", response.model_status)
                    self.assertIn("未采用", response.summary)
                    self.assertTrue(any("未通过校验" in warning for warning in response.warnings))
                else:
                    self.assertEqual(outputs[0], response.candidate_sql)
                    self.assertEqual("SUCCESS", response.model_status)
                    self.assertTrue(any("语义差异" in warning for warning in response.warnings))
                self.assertIn("保留原 SQL", response.reasoning)
                self.assertEqual([1], model.candidate_counts)
