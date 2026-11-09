package com.xinchuang.diagnosis.system;

import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;

import java.util.List;

@Component
@Order(Ordered.HIGHEST_PRECEDENCE)
public class SystemSchemaCompatibilityInitializer implements ApplicationRunner {
    private static final int DIAGNOSIS_CODE_MAX_LENGTH = 512;
    private static final List<SchemaChange> SCHEMA_CHANGES = List.of(
        new SchemaChange(
            "sys_user",
            "avatar_url",
            "ALTER TABLE sys_user ADD COLUMN avatar_url VARCHAR(500) NULL COMMENT '头像地址'"
        ),
        new SchemaChange(
            "sys_role",
            "data_scope",
            "ALTER TABLE sys_role ADD COLUMN data_scope VARCHAR(32) NOT NULL DEFAULT 'ALL' COMMENT '数据权限：ALL/DEPARTMENT/SELF/CUSTOM'"
        ),
        new SchemaChange(
            "sys_role",
            "data_scope_config",
            "ALTER TABLE sys_role ADD COLUMN data_scope_config VARCHAR(500) NULL COMMENT '自定义数据权限配置'"
        ),
        new SchemaChange(
            "kb_instance",
            "created_by",
            "ALTER TABLE kb_instance ADD COLUMN created_by BIGINT NULL"
        ),
        new SchemaChange(
            "kb_instance",
            "updated_by",
            "ALTER TABLE kb_instance ADD COLUMN updated_by BIGINT NULL"
        ),
        new SchemaChange("ledger_db_resource", "monitor_status", "ALTER TABLE ledger_db_resource ADD COLUMN monitor_status VARCHAR(32) NOT NULL DEFAULT 'PENDING' COMMENT '监控可用状态'"),
        new SchemaChange("ledger_db_resource", "monitor_message", "ALTER TABLE ledger_db_resource ADD COLUMN monitor_message VARCHAR(500) NULL COMMENT '监控接入说明或失败原因'"),
        new SchemaChange("ledger_db_resource", "monitor_last_checked_at", "ALTER TABLE ledger_db_resource ADD COLUMN monitor_last_checked_at DATETIME NULL COMMENT '最近监控校验时间'"),
        new SchemaChange("opt_report", "capture_record_id", "ALTER TABLE opt_report ADD COLUMN capture_record_id BIGINT NULL COMMENT 'SQL采集快照ID'"),
        new SchemaChange("opt_report", "diagnosis_code", "ALTER TABLE opt_report ADD COLUMN diagnosis_code VARCHAR(64) NULL COMMENT '规则诊断编码'"),
        new SchemaChange("opt_report", "evidence_json", "ALTER TABLE opt_report ADD COLUMN evidence_json TEXT NULL COMMENT '规则证据JSON'"),
        new SchemaChange("opt_report", "candidate_sql", "ALTER TABLE opt_report ADD COLUMN candidate_sql TEXT NULL COMMENT '模型候选SQL'"),
        new SchemaChange("opt_report", "index_suggestion", "ALTER TABLE opt_report ADD COLUMN index_suggestion TEXT NULL COMMENT '索引建议'"),
        new SchemaChange("opt_report", "model_name_snapshot", "ALTER TABLE opt_report ADD COLUMN model_name_snapshot VARCHAR(150) NULL COMMENT '模型名称快照'"),
        new SchemaChange("opt_report", "model_version_snapshot", "ALTER TABLE opt_report ADD COLUMN model_version_snapshot VARCHAR(100) NULL COMMENT '模型版本快照'"),
        new SchemaChange("opt_report", "model_status", "ALTER TABLE opt_report ADD COLUMN model_status VARCHAR(32) NULL COMMENT '模型状态'"),
        new SchemaChange("opt_report", "model_output_json", "ALTER TABLE opt_report ADD COLUMN model_output_json TEXT NULL COMMENT '模型原始输出JSON'"),
        new SchemaChange("opt_report", "verification_status", "ALTER TABLE opt_report ADD COLUMN verification_status VARCHAR(32) NOT NULL DEFAULT 'NOT_RUN' COMMENT '验证状态'")
,
        new SchemaChange("opt_sql_sample", "optimization_context_json", "ALTER TABLE opt_sql_sample ADD COLUMN optimization_context_json TEXT NULL COMMENT 'SQL优化业务初始条件JSON'"),
        new SchemaChange("opt_sql_capture_record", "optimization_context_json", "ALTER TABLE opt_sql_capture_record ADD COLUMN optimization_context_json TEXT NULL COMMENT 'SQL优化业务初始条件快照JSON'")
    );

    private final JdbcTemplate jdbcTemplate;

    public SystemSchemaCompatibilityInitializer(JdbcTemplate jdbcTemplate) {
        this.jdbcTemplate = jdbcTemplate;
    }

    @Override
    public void run(ApplicationArguments args) {
        SCHEMA_CHANGES.forEach(this::addColumnIfMissing);
        widenDiagnosisCodeColumnIfNeeded();
    }

    private void addColumnIfMissing(SchemaChange change) {
        Integer count = jdbcTemplate.queryForObject(
            "SELECT COUNT(*) FROM information_schema.columns WHERE table_schema = DATABASE() AND table_name = ? AND column_name = ?",
            Integer.class,
            change.tableName(),
            change.columnName()
        );
        if (count == null || count > 0) {
            return;
        }
        jdbcTemplate.execute(change.alterStatement());
    }

    private void widenDiagnosisCodeColumnIfNeeded() {
        Integer length = jdbcTemplate.queryForObject(
            "SELECT CHARACTER_MAXIMUM_LENGTH FROM information_schema.columns WHERE table_schema = DATABASE() AND table_name = ? AND column_name = ?",
            Integer.class,
            "opt_report",
            "diagnosis_code"
        );
        if (length != null && length < DIAGNOSIS_CODE_MAX_LENGTH) {
            jdbcTemplate.execute("ALTER TABLE opt_report MODIFY COLUMN diagnosis_code VARCHAR(512) NULL COMMENT '规则诊断编码'");
        }
    }

    private record SchemaChange(String tableName, String columnName, String alterStatement) {
    }
}
