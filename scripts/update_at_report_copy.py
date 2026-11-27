"""Refresh the old AT report wording without touching edited reports or samples."""

import json

import pymysql

from setup_at_demo import MODEL_CODE, settings


OLD_SUGGESTION = "演示结果仅用于核对AT模型推理和平台展示，不作为生产运维告警。"
NEW_SUGGESTION = (
    "请按异常样本位置检查对应时段的38维指标变化，并关联数据库日志、慢SQL、"
    "连接数和主机资源使用情况；确认异常是否持续及影响范围后，针对定位到的原因处理并复测。"
)


def main() -> None:
    config = settings()
    connection = pymysql.connect(
        host=config.get("DB_HOST", "127.0.0.1"),
        port=int(config.get("DB_PORT", "3306")),
        user=config.get("DB_USERNAME", "root"),
        password=config.get("DB_PASSWORD", ""),
        database=config.get("DB_NAME", "xc_diagnosis"),
        charset="utf8mb4",
        autocommit=False,
    )
    updated = 0
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT id,forecast_description,trend_json,anomaly_score,score_threshold "
                "FROM fault_report WHERE model_code=%s AND deleted=0 "
                "AND forecast_description LIKE %s AND handle_suggestion=%s",
                (MODEL_CODE, "SMD测试集的38维演示样本%", OLD_SUGGESTION),
            )
            for report_id, old_description, trend_json, peak, threshold in cursor.fetchall():
                points = json.loads(trend_json)
                positions = [str(point.get("index", index)) for index, point in enumerate(points)
                             if point.get("anomaly")]
                description = (
                    f"AT模型对{len(points)}条38维时序数据完成检测，识别出{len(positions)}个异常点；"
                    f"最高异常分数为{peak:.6f}，检测阈值为{threshold:.6f}。"
                    f"异常样本位置（从0开始）：{'、'.join(positions) or '无'}。"
                    "请结合运行记录确认原因和影响范围。"
                )
                cursor.execute(
                    "UPDATE fault_report SET forecast_description=%s,handle_suggestion=%s "
                    "WHERE id=%s AND model_code=%s AND deleted=0 "
                    "AND forecast_description=%s AND handle_suggestion=%s",
                    (description, NEW_SUGGESTION, report_id, MODEL_CODE,
                     old_description, OLD_SUGGESTION),
                )
                updated += cursor.rowcount
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    print(f"Updated {updated} existing AT reports")


if __name__ == "__main__":
    main()
