import unittest
from unittest.mock import patch
from types import SimpleNamespace

from service import TimeSeriesAnomalyService, TimeSeriesRequest, SqlOptimizationRequestModel


class ServiceContractTests(unittest.TestCase):
    def test_sql_inference_timeout_allows_slow_local_model_requests(self):
        self.assertEqual(300, TimeSeriesAnomalyService.config["traffic"]["timeout"])

    def test_existing_predict_contract_is_unchanged(self):
        response = TimeSeriesAnomalyService().predict(TimeSeriesRequest(
            requestId="predict-1",
            timestamps=[1, 2, 3],
            features={"cpu": [1, 1, 10]},
        ))
        self.assertEqual("predict-1", response.requestId)
        self.assertEqual(3, response.pointCount)

    def test_sql_endpoint_maps_qwen_result(self):
        service = TimeSeriesAnomalyService()
        fake = SimpleNamespace(to_dict=lambda: {
                "contractVersion": "sql-optimization-1.0",
                "requestId": "sql-1",
                "modelCode": "qwen",
                "modelVersion": "test",
                "summary": "ok",
                "optimizationType": "INDEX",
                "candidateSql": "SELECT id FROM orders;",
                "indexSuggestion": "none",
                "risk": "LOW",
                "reasoning": "evidence",
                "confidence": 0.8,
                "validation": {"read_only": True},
            })
        with patch.object(service.sql_engine, "optimize", return_value=fake):
            response = service.optimize(SqlOptimizationRequestModel(
                requestId="sql-1", sql="SELECT * FROM orders;"
            ))
        self.assertEqual("sql-1", response["requestId"])
        self.assertEqual("INDEX", response["optimizationType"])


if __name__ == "__main__":
    unittest.main()
