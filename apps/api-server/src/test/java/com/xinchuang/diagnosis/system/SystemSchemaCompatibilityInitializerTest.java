package com.xinchuang.diagnosis.system;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.contains;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.springframework.boot.DefaultApplicationArguments;
import org.springframework.jdbc.core.JdbcTemplate;

class SystemSchemaCompatibilityInitializerTest {
    @Test
    void appliesOnlyPredefinedDdlForMissingColumns() {
        JdbcTemplate jdbcTemplate = org.mockito.Mockito.mock(JdbcTemplate.class);
        when(jdbcTemplate.queryForObject(any(String.class), eq(Integer.class), any(), any())).thenReturn(0);
        when(jdbcTemplate.queryForObject(contains("CHARACTER_MAXIMUM_LENGTH"), eq(Integer.class), any(), any())).thenReturn(512);

        new SystemSchemaCompatibilityInitializer(jdbcTemplate).run(new DefaultApplicationArguments());

        verify(jdbcTemplate, times(20)).execute(any(String.class));
        verify(jdbcTemplate).execute("ALTER TABLE sys_user ADD COLUMN avatar_url VARCHAR(500) NULL COMMENT '头像地址'");
        verify(jdbcTemplate).execute("ALTER TABLE sys_role ADD COLUMN data_scope VARCHAR(32) NOT NULL DEFAULT 'ALL' COMMENT '数据权限：ALL/DEPARTMENT/SELF/CUSTOM'");
        verify(jdbcTemplate).execute("ALTER TABLE sys_role ADD COLUMN data_scope_config VARCHAR(500) NULL COMMENT '自定义数据权限配置'");
        verify(jdbcTemplate).execute("ALTER TABLE kb_instance ADD COLUMN created_by BIGINT NULL");
        verify(jdbcTemplate).execute("ALTER TABLE kb_instance ADD COLUMN updated_by BIGINT NULL");
        verify(jdbcTemplate).execute("ALTER TABLE ledger_db_resource ADD COLUMN monitor_status VARCHAR(32) NOT NULL DEFAULT 'PENDING' COMMENT '监控可用状态'");
        verify(jdbcTemplate).execute("ALTER TABLE ledger_db_resource ADD COLUMN monitor_message VARCHAR(500) NULL COMMENT '监控接入说明或失败原因'");
        verify(jdbcTemplate).execute("ALTER TABLE ledger_db_resource ADD COLUMN monitor_last_checked_at DATETIME NULL COMMENT '最近监控校验时间'");
        verify(jdbcTemplate).execute("ALTER TABLE opt_sql_sample ADD COLUMN optimization_context_json TEXT NULL COMMENT 'SQL优化业务初始条件JSON'");
        verify(jdbcTemplate).execute("ALTER TABLE opt_sql_capture_record ADD COLUMN optimization_context_json TEXT NULL COMMENT 'SQL优化业务初始条件快照JSON'");
    }

    @Test
    void skipsDdlWhenColumnsAlreadyExist() {
        JdbcTemplate jdbcTemplate = org.mockito.Mockito.mock(JdbcTemplate.class);
        when(jdbcTemplate.queryForObject(any(String.class), eq(Integer.class), any(), any())).thenReturn(1);
        when(jdbcTemplate.queryForObject(contains("CHARACTER_MAXIMUM_LENGTH"), eq(Integer.class), any(), any())).thenReturn(512);

        new SystemSchemaCompatibilityInitializer(jdbcTemplate).run(new DefaultApplicationArguments());

        verify(jdbcTemplate, never()).execute(any(String.class));
    }

    @Test
    void widensExistingDiagnosisCodeColumnWhenItCannotStoreAllRuleCodes() {
        JdbcTemplate jdbcTemplate = org.mockito.Mockito.mock(JdbcTemplate.class);
        when(jdbcTemplate.queryForObject(any(String.class), eq(Integer.class), any(), any())).thenReturn(1);
        when(jdbcTemplate.queryForObject(contains("CHARACTER_MAXIMUM_LENGTH"), eq(Integer.class), eq("opt_report"), eq("diagnosis_code"))).thenReturn(64);

        new SystemSchemaCompatibilityInitializer(jdbcTemplate).run(new DefaultApplicationArguments());

        verify(jdbcTemplate).execute("ALTER TABLE opt_report MODIFY COLUMN diagnosis_code VARCHAR(512) NULL COMMENT '规则诊断编码'");
    }
}
