"""Provision the local AT demo database and its platform selection records.

This script only inserts missing demo rows. It never replaces sample values or
existing task/report data. Run it after the platform's main schema exists.
"""

import csv
import gzip
import math
import re
from pathlib import Path

import pymysql


ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = ROOT / "deploy" / "windows" / ".env"
FIXTURE = ROOT / "apps" / "model-server" / "demo" / "at_smd_1000.csv.gz"
AT_SCHEMA = "分布式数据库"
AT_TABLE = f"`{AT_SCHEMA}`.`at_timeseries_sample`"
RESOURCE_ID = 1900000000000009001
MODEL_ID = 1900000000000009002
TASK_ID = 1900000000000009003
MODEL_CODE = "anomaly-transformer-smd"
TASK_CODE = "AT-DEMO-38D-001"
FEATURES = [f"f{i:02d}" for i in range(1, 39)]


def settings() -> dict[str, str]:
    if not ENV_FILE.exists():
        raise RuntimeError("deploy/windows/.env is missing")
    values = {}
    for line in ENV_FILE.read_text(encoding="utf-8-sig").splitlines():
        match = re.fullmatch(r"([A-Z0-9_]+)=(.*)", line.strip())
        if match:
            values[match.group(1)] = match.group(2)
    if not re.fullmatch(r"[A-Za-z0-9_]+", values.get("DB_NAME", "xc_diagnosis")):
        raise RuntimeError("DB_NAME must contain only letters, numbers, and underscores")
    return values


def fixture_rows() -> list[tuple]:
    with gzip.open(FIXTURE, "rt", newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream)
        expected = ["sample_index", "source_index", "original_label", *FEATURES]
        if reader.fieldnames != expected:
            raise RuntimeError("AT fixture header is invalid")
        rows = []
        for record in reader:
            features = [float(record[name]) for name in FEATURES]
            if not all(math.isfinite(value) for value in features):
                raise RuntimeError("AT fixture contains a non-finite feature")
            rows.append((int(record["sample_index"]), int(record["source_index"]),
                         int(record["original_label"]), *features))
    if len(rows) != 1000 or [row[0] for row in rows] != list(range(1000)):
        raise RuntimeError("AT fixture must contain exactly 1000 ordered samples")
    if [row[1] for row in rows] != list(range(15649, 16649)) or any(row[2] not in (0, 1) for row in rows):
        raise RuntimeError("AT fixture source positions or original labels are invalid")
    return rows


def require_matching_rows(actual: list[tuple], expected: list[tuple], complete: bool = False) -> None:
    """Reject conflicting existing data without replacing it."""
    by_index = {row[0]: row for row in expected}
    for row in actual:
        reference = by_index.get(row[0])
        if reference is None or row[:3] != reference[:3] or not all(
            value is not None and math.isfinite(float(value))
            and math.isclose(float(value), target, rel_tol=1e-8, abs_tol=1e-9)
            for value, target in zip(row[3:], reference[3:])
        ) or len(row) != len(reference):
            raise RuntimeError(f"AT sample conflict at sample_index={row[0]}; existing data was not replaced")
    if complete and (len(actual) != 1000 or {row[0] for row in actual} != set(range(1000))):
        raise RuntimeError("AT database must contain exactly 1000 matching samples")


def provision() -> None:
    from verify_at_assets import verify_assets
    verify_assets()
    config = settings()
    rows = fixture_rows()
    connection = pymysql.connect(
        host=config.get("DB_HOST", "127.0.0.1"),
        port=int(config.get("DB_PORT", "3306")),
        user=config.get("DB_USERNAME", "root"),
        password=config.get("DB_PASSWORD", ""),
        database=config.get("DB_NAME", "xc_diagnosis"),
        charset="utf8mb4",
        autocommit=False,
    )
    try:
        with connection.cursor() as cursor:
            cursor.execute(f"CREATE DATABASE IF NOT EXISTS `{AT_SCHEMA}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
            feature_ddl = ", ".join(f"`{name}` DOUBLE NOT NULL" for name in FEATURES)
            cursor.execute(
                f"CREATE TABLE IF NOT EXISTS {AT_TABLE} ("
                "sample_index INT PRIMARY KEY, source_index INT NOT NULL UNIQUE, "
                "original_label TINYINT NOT NULL, " + feature_ddl + ") ENGINE=InnoDB"
            )
            columns = ["sample_index", "source_index", "original_label", *FEATURES]
            placeholders = ", ".join(["%s"] * len(columns))
            select_sql = "SELECT " + ", ".join(f"`{name}`" for name in columns) + f" FROM {AT_TABLE} ORDER BY sample_index"
            cursor.execute(select_sql + " FOR UPDATE")
            existing_rows = list(cursor.fetchall())
            require_matching_rows(existing_rows, rows)
            existing_indices = {row[0] for row in existing_rows}
            missing_rows = [row for row in rows if row[0] not in existing_indices]
            insert_sql = (f"INSERT INTO {AT_TABLE} ("
                          + ", ".join(f"`{name}`" for name in columns) + ") VALUES (" + placeholders + ")")
            for offset in range(0, len(missing_rows), 100):
                cursor.executemany(insert_sql, missing_rows[offset:offset + 100])
            cursor.execute(select_sql)
            require_matching_rows(list(cursor.fetchall()), rows, complete=True)

            cursor.execute(
                "INSERT IGNORE INTO ai_model (id,model_code,model_name,model_type,model_version,provider,description,status,created_at,updated_at,deleted) "
                "VALUES (%s,%s,%s,'FAULT_PREDICTION',%s,%s,%s,'ENABLED',NOW(),NOW(),0)",
                (MODEL_ID, MODEL_CODE, "Anomaly Transformer（SMD 38维演示）",
                 "anomaly-transformer-smd-1.0.0", "THUML / 本地演示",
                 "多变量时序异常检测"),
            )
            cursor.execute("SELECT model_code,status FROM ai_model WHERE id=%s AND deleted=0", (MODEL_ID,))
            if cursor.fetchone() != (MODEL_CODE, "ENABLED"):
                raise RuntimeError("AT model ID is occupied or model is disabled")
            cursor.execute("UPDATE ai_model SET description=%s,updated_at=NOW() WHERE id=%s AND description<>%s",
                           ("多变量时序异常检测", MODEL_ID, "多变量时序异常检测"))

            # Only migrate the resource already linked to our known demo task.
            cursor.execute("SELECT task_code,model_id,target_id FROM ai_task WHERE id=%s AND deleted=0", (TASK_ID,))
            previous_task = cursor.fetchone()
            if previous_task is not None and previous_task != (TASK_CODE, MODEL_ID, RESOURCE_ID):
                raise RuntimeError("AT demo task ID is occupied")

            cursor.execute(
                "INSERT IGNORE INTO ledger_db_resource "
                "(id,name,public_ip,private_ip,owner_name,status,monitor_status,monitor_message,created_at,updated_at,deleted) "
                "VALUES (%s,%s,'127.0.0.1','127.0.0.1',%s,'NORMAL','PENDING',%s,NOW(),NOW(),0)",
                (RESOURCE_ID, AT_SCHEMA, "本地演示", "SMD演示数据源；AT任务直接读取样本库，不使用Prometheus"),
            )
            cursor.execute("SELECT name FROM ledger_db_resource WHERE id=%s AND deleted=0", (RESOURCE_ID,))
            resource = cursor.fetchone()
            if resource is None or (resource[0] != AT_SCHEMA and previous_task is None):
                raise RuntimeError("AT resource ID is occupied; no unrelated resource was renamed")
            cursor.execute("UPDATE ledger_db_resource SET name=%s,updated_at=NOW() WHERE id=%s AND name<>%s",
                           (AT_SCHEMA, RESOURCE_ID, AT_SCHEMA))

            cursor.execute(
                "INSERT IGNORE INTO ai_task "
                "(id,task_code,task_name,task_type,model_id,model_name_snapshot,target_type,target_id,target_name_snapshot,"
                "metric_codes,param_json,schedule_rule,status,execution_count,result_count,created_at,updated_at,deleted) "
                "VALUES (%s,%s,%s,'FAULT_PREDICTION',%s,%s,'DB_RESOURCE',%s,%s,%s,%s,'[]','ENABLED',0,0,NOW(),NOW(),0)",
                (TASK_ID, TASK_CODE, "分布式数据库 38维异常检测演示", MODEL_ID,
                 "Anomaly Transformer（SMD 38维演示）", RESOURCE_ID, AT_SCHEMA,
                 "AT_38D", '{"demo":true,"dataset":"SMD","contractVersion":"1.0"}'),
            )
            cursor.execute("SELECT task_code,model_id,target_id FROM ai_task WHERE id=%s AND deleted=0", (TASK_ID,))
            if cursor.fetchone() != (TASK_CODE, MODEL_ID, RESOURCE_ID):
                raise RuntimeError("AT demo task ID is occupied")
            cursor.execute(
                "UPDATE ai_task SET task_name=%s,target_name_snapshot=%s,updated_at=NOW() "
                "WHERE id=%s AND (task_name<>%s OR target_name_snapshot<>%s)",
                ("分布式数据库 38维异常检测演示", AT_SCHEMA, TASK_ID, "分布式数据库 38维异常检测演示", AT_SCHEMA),
            )
        connection.commit()
        print("AT database ready: 1000 rows x 38 features; model, resource and task registered")
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


if __name__ == "__main__":
    provision()
