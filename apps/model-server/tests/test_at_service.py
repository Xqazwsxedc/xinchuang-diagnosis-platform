import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from pydantic import ValidationError
from bentoml.exceptions import InvalidArgument
from anomaly_transformer_service import AnomalyTransformerAnomalyService, TimeSeriesRequest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
from setup_at_demo import fixture_rows, require_matching_rows
from verify_at_assets import verify_assets


def payload():
    return {"requestId": "at-contract-test", "timestamps": list(range(1000)),
            "features": {f"f{i:02d}": [0.5] * 1000 for i in range(1, 39)}}


class AtServiceTests(unittest.TestCase):
    def test_scores_threshold_and_anomalies_use_the_same_precision(self):
        scores = np.arange(1000, dtype=float) * 1e-10
        with patch("anomaly_transformer_service.AnomalyTransformerScorer") as scorer:
            scorer.return_value.detect.return_value = scores
            response = AnomalyTransformerAnomalyService().predict(TimeSeriesRequest(**payload()))
        self.assertEqual(1000, len(response.scores))
        self.assertEqual(scores.max(), max(response.scores))
        self.assertEqual([i for i, s in enumerate(response.scores) if s >= response.scoreThreshold],
                         [p.index for p in response.anomalies])
        for point in response.anomalies:
            self.assertEqual(response.scores[point.index], point.score)
            self.assertEqual(point.index, point.timestamp)

    def test_rejects_missing_features_labels_and_invalid_model_scores(self):
        with patch("anomaly_transformer_service.AnomalyTransformerScorer") as scorer:
            service = AnomalyTransformerAnomalyService()
            p = payload(); p["features"]["original_label"] = [1] * 1000
            with self.assertRaises(InvalidArgument):
                service.predict(TimeSeriesRequest(**p))
            p = payload(); del p["features"]["f38"]
            with self.assertRaises(InvalidArgument):
                service.predict(TimeSeriesRequest(**p))
            for invalid in (np.full(1000, np.nan), np.zeros(999)):
                scorer.return_value.detect.return_value = invalid
                with self.assertRaises(InvalidArgument):
                    service.predict(TimeSeriesRequest(**payload()))

    def test_request_rejects_missing_rows_non_finite_features_and_unordered_time(self):
        bad = payload(); bad["timestamps"] = bad["timestamps"][:-1]
        nan = payload(); nan["features"]["f01"][0] = float("nan")
        time = payload(); time["timestamps"][2] = 0
        for invalid in (bad, nan, time):
            with self.assertRaises(ValidationError):
                TimeSeriesRequest(**invalid)

    def test_fixture_and_portable_assets_match_and_conflicts_are_rejected(self):
        verify_assets()
        rows = fixture_rows()
        require_matching_rows(rows, rows, complete=True)
        require_matching_rows(rows[:2], rows)
        for replacement in ((0, 1, 0, *rows[0][3:]), (*rows[0][:3], 999.0, *rows[0][4:])):
            with self.assertRaisesRegex(RuntimeError, "conflict"):
                require_matching_rows([replacement], rows)
        with self.assertRaises(RuntimeError):
            require_matching_rows(rows[:-1], rows, complete=True)


if __name__ == "__main__":
    unittest.main()
