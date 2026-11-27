"""HTTP smoke test using the deliverable 1000 by 38 AT fixture."""

import csv
import gzip
import json
import math
import sys
import urllib.error
import urllib.request
from pathlib import Path


def main() -> None:
    fixture = Path(__file__).parent / "demo" / "at_smd_1000.csv.gz"
    with gzip.open(fixture, "rt", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    features = {f"f{i:02d}": [float(row[f"f{i:02d}"]) for row in rows] for i in range(1, 39)}
    invalid_dimension = "--invalid-dimension" in sys.argv
    if invalid_dimension:
        del features["f38"]
    body = {
        "contractVersion": "1.0",
        "requestId": "smoke-1",
        "modelCode": "anomaly-transformer-smd",
        "timestamps": list(range(1, 1001)),
        "features": features,
        "threshold": 1.5,
    }
    request = urllib.request.Request(
        "http://127.0.0.1:3001/predict",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    if invalid_dimension:
        try:
            urllib.request.urlopen(request, timeout=30)
        except urllib.error.HTTPError as error:
            assert error.code in (400, 422), error.code
            print(f"invalid 37-dimensional request rejected: HTTP {error.code}")
            return
        raise AssertionError("AT service accepted an invalid 37-dimensional request")
    response = json.load(urllib.request.urlopen(request, timeout=300))
    print("pointCount:", response["pointCount"])
    print("scores:", len(response["scores"]))
    print("scoreThreshold:", response["scoreThreshold"])
    print("anomalies:", len(response["anomalies"]))
    assert response["pointCount"] == len(response["scores"]) == 1000
    scores = response["scores"]
    threshold = response["scoreThreshold"]
    assert all(math.isfinite(score) for score in scores)
    assert math.isfinite(threshold)
    assert response["modelCode"] == body["modelCode"]
    assert response["modelVersion"]
    expected = [index for index, score in enumerate(scores) if score >= threshold]
    assert [point["index"] for point in response["anomalies"]] == expected
    for point in response["anomalies"]:
        assert point["score"] == scores[point["index"]]
        assert point["timestamp"] == body["timestamps"][point["index"]]
        assert point["metricCode"] == "combined"
    if response["anomalies"]:
        print("first anomaly:", response["anomalies"][0])


if __name__ == "__main__":
    main()
