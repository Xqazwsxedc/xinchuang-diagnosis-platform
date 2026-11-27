"""Verify the running worker using one explicitly named manual test execution.

Does not change input samples or require browser/login credentials. This checks
the asynchronous worker and storage; it does not claim authenticated API coverage.
"""
import json
import time
import pymysql
from verify_at_demo import connect, snapshot
from setup_at_demo import TASK_ID, provision


def verify():
    before = snapshot()
    provision(); provision()
    if snapshot() != before:
        raise RuntimeError("Repeated initialization changed samples or historical counters")
    execution_id = time.time_ns()
    with connect() as connection:
        connection.begin()
        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    "INSERT INTO task_exec_record "
                    "(id,task_id,task_type,task_name_snapshot,execution_status,trigger_type,start_time,"
                    "input_start_time,input_end_time,result_count,created_at,updated_at,deleted) "
                    "VALUES (%s,%s,'FAULT_PREDICTION','分布式数据库 AT链路验收','PENDING','MANUAL',"
                    "NOW(),DATE_SUB(NOW(),INTERVAL 999 MINUTE),NOW(),0,NOW(),NOW(),0)", (execution_id, TASK_ID))
                cursor.execute("UPDATE ai_task SET execution_count=COALESCE(execution_count,0)+1,last_exec_time=NOW() WHERE id=%s", (TASK_ID,))
            connection.commit()
        except Exception:
            connection.rollback()
            raise
    deadline = time.monotonic() + 640
    while time.monotonic() < deadline:
        with connect() as connection, connection.cursor() as cursor:
            cursor.execute("SELECT execution_status,error_message,result_count FROM task_exec_record WHERE id=%s", (execution_id,))
            status, error, count = cursor.fetchone()
        if status in ("SUCCESS", "FAILED"):
            break
        time.sleep(2)
    else:
        raise RuntimeError("Worker did not reach a terminal state")
    if status != "SUCCESS" or count != 1:
        raise RuntimeError(f"Worker failed: {status}; {error}")
    with connect() as connection, connection.cursor(pymysql.cursors.DictCursor) as cursor:
        cursor.execute("SELECT * FROM fault_report WHERE execution_id=%s AND deleted=0", (execution_id,))
        reports = cursor.fetchall()
    if len(reports) != 1:
        raise RuntimeError("Worker must persist exactly one report")
    report = reports[0]
    points = json.loads(report["trend_json"])
    threshold = report["score_threshold"]
    anomalies = [p["index"] for p in points if p["anomaly"]]
    if (len(points) != 1000 or [p["index"] for p in points] != list(range(1000))
            or anomalies != [p["index"] for p in points if p["value"] >= threshold]
            or max(p["value"] for p in points) != report["anomaly_score"]
            or report["model_code"] != "anomaly-transformer-smd" or not report["model_version"]
            or report["risk_level"] != "UNASSESSED" or report["confidence"] is not None):
        raise RuntimeError("Report scores, positions, threshold, risk or version are inconsistent")
    after = snapshot()
    if after[0] != before[0] or after[2] != before[2] + 1 or after[3] != before[3] + 1:
        raise RuntimeError("Input samples changed or execution/report counts are inconsistent")
    print(json.dumps({"executionId": str(execution_id), "reportCode": report["report_code"],
                      "status": status, "reportCount": 1, "scoreCount": len(points),
                      "modelVersion": report["model_version"], "peak": report["anomaly_score"],
                      "threshold": threshold, "anomalyIndices": anomalies,
                      "samplesUnchanged": True, "setupIdempotent": True}))


if __name__ == "__main__":
    verify()
