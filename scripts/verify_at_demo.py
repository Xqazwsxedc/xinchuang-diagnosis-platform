"""Exercise the asynchronous AT worker against the local demo database.

This inserts a MANUAL execution just as the task API does. In missing mode it
temporarily removes one fixture row and restores it in a finally block.
"""

import argparse
import json
import time

import pymysql

from setup_at_demo import TASK_ID, provision, settings


def connect():
    config = settings()
    return pymysql.connect(
        host=config.get("DB_HOST", "127.0.0.1"),
        port=int(config.get("DB_PORT", "3306")),
        user=config.get("DB_USERNAME", "root"),
        password=config.get("DB_PASSWORD", ""),
        database=config.get("DB_NAME", "xc_diagnosis"),
        charset="utf8mb4",
        autocommit=False,
    )


def verify(mode: str) -> None:
    connection = connect()
    removed = False
    execution_id = time.time_ns()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT DATA_TYPE FROM information_schema.columns WHERE table_schema=DATABASE() "
                "AND table_name='fault_report' AND column_name='trend_json'"
            )
            if cursor.fetchone() != ("mediumtext",):
                raise RuntimeError("API schema migration has not widened fault_report.trend_json")
            if mode == "missing":
                cursor.execute("DELETE FROM `AT数据库`.`at_timeseries_sample` WHERE sample_index=999")
                if cursor.rowcount != 1:
                    raise RuntimeError("Could not stage missing sample case")
                removed = True
                connection.commit()
            cursor.execute(
                "INSERT INTO task_exec_record "
                "(id, task_id, task_type, task_name_snapshot, execution_status, trigger_type, "
                "start_time, input_start_time, input_end_time, result_count, created_at, updated_at, deleted) "
                "VALUES (%s,%s,'FAULT_PREDICTION','AT数据库 38维异常检测演示','PENDING','MANUAL',"
                "NOW(),DATE_SUB(NOW(),INTERVAL 999 MINUTE),NOW(),0,NOW(),NOW(),0)",
                (execution_id, TASK_ID),
            )
            cursor.execute(
                "UPDATE ai_task SET execution_count=COALESCE(execution_count,0)+1,last_exec_time=NOW() "
                "WHERE id=%s", (TASK_ID,)
            )
        connection.commit()

        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            with connection.cursor() as cursor:
                cursor.execute("SELECT execution_status,error_message,result_count FROM task_exec_record WHERE id=%s", (execution_id,))
                status, error, count = cursor.fetchone()
            connection.commit()
            if status in ("SUCCESS", "FAILED"):
                break
            time.sleep(2)
        else:
            raise RuntimeError("AT execution did not finish within 90 seconds")

        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT model_code,model_version,risk_level,confidence,anomaly_score,score_threshold,trend_json "
                "FROM fault_report WHERE execution_id=%s AND deleted=0", (execution_id,)
            )
            reports = cursor.fetchall()
        if mode == "missing":
            if status != "FAILED" or reports or "1000" not in (error or ""):
                raise RuntimeError(f"Missing sample case failed: {status}, {error}, {len(reports)} reports")
            print(f"missing sample: FAILED, no report; execution={execution_id}; reason={error}")
        elif mode == "offline":
            if status != "FAILED" or reports or "BentoML" not in (error or ""):
                raise RuntimeError(f"Offline AT case failed: {status}, {error}, {len(reports)} reports")
            print(f"AT offline: FAILED, no report; execution={execution_id}; reason={error}")
        else:
            if status != "SUCCESS" or count != 1 or len(reports) != 1:
                raise RuntimeError(f"Success case failed: {status}, {error}, {len(reports)} reports")
            model, version, risk, confidence, peak, threshold, trend_json = reports[0]
            points = json.loads(trend_json)
            anomalies = [point["index"] for point in points if point["anomaly"]]
            if model != "anomaly-transformer-smd" or risk != "UNASSESSED" or confidence is not None or len(points) != 1000 or len(anomalies) != 5:
                raise RuntimeError("AT report content is incomplete")
            print(f"success: execution={execution_id}; version={version}; peak={peak:.6f}; "
                  f"threshold={threshold:.6f}; scores={len(points)}; anomalies={anomalies}")
    finally:
        connection.close()
        if removed:
            provision()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("success", "missing", "offline"))
    verify(parser.parse_args().mode)
