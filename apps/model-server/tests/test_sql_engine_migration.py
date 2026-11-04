import unittest

from sql_engine.model_manager import ModelUnavailableError
from sql_engine.optimization_engine import QwenSqlOptimizationEngine
from sql_engine.contracts import SqlOptimizationRequest


class FakeModel:
    def __init__(self, output="SELECT id FROM orders;"):
        self.output = output
        self.prompt = ""

    def infer(self, task, prompt, max_tokens):
        self.prompt = prompt
        return self.output, "Qwen/Qwen2.5-Coder-3B-Instruct"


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
        self.assertIn("FULL_SCAN", model.prompt)
        self.assertTrue(response.candidate_sql.startswith("SELECT"))

    def test_write_candidate_is_rejected(self):
        model = FakeModel("ALTER TABLE orders ADD INDEX idx_total(total);")
        with self.assertRaises(ModelUnavailableError):
            QwenSqlOptimizationEngine(model).optimize(SqlOptimizationRequest(
                request_id="exec-2", sql="SELECT * FROM orders;"
            ))


if __name__ == "__main__":
    unittest.main()
