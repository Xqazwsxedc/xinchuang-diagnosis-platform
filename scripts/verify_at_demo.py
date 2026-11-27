"""Verify the real authenticated task API without removing any input samples.

Only creates one normal manual execution and its report. Failure injection belongs
in the isolated Java/Python tests, not in the live demonstration database.
"""
import argparse
import hashlib
import json
import os
import time
from pathlib import Path
from urllib.request import Request, urlopen

import pymysql
from setup_at_demo import AT_SCHEMA, AT_TABLE, TASK_ID, provision, settings, fixture_rows, require_matching_rows


def connect():
    config = settings()
    return pymysql.connect(host=config.get("DB_HOST", "127.0.0.1"), port=int(config.get("DB_PORT", "3306")),
                           user=config.get("DB_USERNAME", "root"), password=config.get("DB_PASSWORD", ""),
                           database=config.get("DB_NAME", "xc_diagnosis"), charset="utf8mb4", autocommit=True)


def snapshot():
    with connect() as connection, connection.cursor() as cursor:
        cursor.execute(f"SELECT * FROM {AT_TABLE} ORDER BY sample_index")
        rows = list(cursor.fetchall())
        require_matching_rows(rows, fixture_rows(), complete=True)
        cursor.execute("SELECT execution_count,result_count FROM ai_task WHERE id=%s", (TASK_ID,))
        task = cursor.fetchone()
        cursor.execute("SELECT COUNT(*) FROM task_exec_record WHERE task_id=%s", (TASK_ID,))
        executions = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM fault_report WHERE task_id=%s", (TASK_ID,))
        reports = cursor.fetchone()[0]
        cursor.execute("SELECT table_name FROM information_schema.tables WHERE table_schema=%s", (AT_SCHEMA,))
        if cursor.fetchall() != (("at_timeseries_sample",),):
            raise RuntimeError("Sample schema must only contain the input table")
    return hashlib.sha256(repr(rows).encode()).hexdigest(), task, executions, reports


def api(base, path, data=None, token=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    request = Request(base.rstrip("/") + path, headers=headers,
                      data=None if data is None else json.dumps(data).encode())
    with urlopen(request, timeout=15) as response:
        envelope = json.load(response)
    if envelope.get("code") != 200:
        raise RuntimeError("AT API verification failed: " + str(envelope.get("message")))
    return envelope["data"]


def verify(base, credentials, expect):
    before = snapshot()
    provision(); provision()
    if snapshot() != before:
        raise RuntimeError("Repeated setup changed samples or existing execution/report counts")
    token = api(base, "/auth/login", credentials)["token"]
    detail = api(base, f"/ai/fault-prediction/tasks/{TASK_ID}", token=token)
    if detail["targetNameSnapshot"] != AT_SCHEMA or detail["metricCodes"] != "AT_38D":
        raise RuntimeError("AT task has incorrect resource or metric configuration")
    execution = api(base, f"/ai/fault-prediction/tasks/{TASK_ID}/execute", {"triggerType": "MANUAL"}, token)
    deadline = time.monotonic() + 640
    while time.monotonic() < deadline:
        detail = api(base, f"/ai/fault-prediction/tasks/{TASK_ID}", token=token)
        record = next((r for r in detail["executionRecords"] if r["id"] == execution["id"]), None)
        if record and record["executionStatus"] in ("SUCCESS", "FAILED"):
            break
        time.sleep(2)
    else:
        raise RuntimeError("AT execution failed to reach a terminal state")
    reports = [r for r in detail["faultReports"] if r.get("executionId") == execution["id"]]
    if expect == "FAILED":
        if record["executionStatus"] != "FAILED" or reports or record["resultCount"] != 0:
            raise RuntimeError("Failed execution unexpectedly produced a success report")
        print(json.dumps({"execution": execution["id"], "status": "FAILED", "reportCount": 0}))
        return
    if record["executionStatus"] != "SUCCESS" or record["resultCount"] != 1 or len(reports) != 1:
        raise RuntimeError("AT success verification failed: " + str(record.get("errorMessage")))
    report = reports[0]
    points = json.loads(report["trendJson"])
    threshold = report["scoreThreshold"]
    anomalies = [p["index"] for p in points if p["anomaly"]]
    if (len(points) != 1000 or [p["index"] for p in points] != list(range(1000))
            or anomalies != [p["index"] for p in points if p["value"] >= threshold]
            or max(p["value"] for p in points) != report["anomalyScore"]
            or not report.get("modelVersion") or report["riskLevel"] != "UNASSESSED"
            or report.get("confidence") is not None):
        raise RuntimeError("AT report scores, threshold or anomaly positions are inconsistent")
    print(json.dumps({"execution": execution["id"], "status": "SUCCESS", "reportCount": 1,
                      "scoreCount": len(points), "modelVersion": report["modelVersion"],
                      "peak": report["anomalyScore"], "threshold": threshold,
                      "anomalyIndices": anomalies, "setupIdempotent": True}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api-url", default="http://127.0.0.1:8080/api")
    parser.add_argument("--credentials", type=Path, help="Local JSON with username/password; never printed")
    parser.add_argument("--expect", choices=("SUCCESS", "FAILED"), default="SUCCESS")
    args = parser.parse_args()
    credentials = (json.loads(args.credentials.read_text(encoding="utf-8-sig")) if args.credentials else
                   {"username": os.environ.get("AT_VERIFY_USERNAME", "admin"), "password": os.environ.get("AT_VERIFY_PASSWORD", "")})
    if not credentials.get("password"):
        parser.error("Set AT_VERIFY_PASSWORD or provide --credentials with a local JSON file")
    verify(args.api_url, {k: credentials[k] for k in ("username", "password")}, args.expect)
