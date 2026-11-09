package com.xinchuang.diagnosis.ai.optimization;

import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

@Component
@Order(Ordered.HIGHEST_PRECEDENCE + 1)
public class PerformanceOptimizationDataInitializer implements ApplicationRunner {
    private static final long QWEN_MODEL_ID = 1900000000000003003L;
    private static final String QWEN_MODEL = "Qwen/Qwen2.5-Coder-3B-Instruct";
    private final JdbcTemplate jdbcTemplate;

    public PerformanceOptimizationDataInitializer(JdbcTemplate jdbcTemplate) {
        this.jdbcTemplate = jdbcTemplate;
    }

    @Override
    @Transactional(rollbackFor = Exception.class)
    public void run(ApplicationArguments args) {
        // 仅迁移内置性能优化配置，保留任务和模型的启停状态。
        jdbcTemplate.update("""
            UPDATE ai_model SET model_code = 'QWEN2.5-CODER-3B-INSTRUCT', model_name = ?,
                model_version = 'Qwen2.5-Coder-3B-Instruct', provider = 'Qwen',
                description = '使用本地 Qwen2.5-Coder-3B-Instruct 分析 SQL、执行计划与优化上下文，生成优化建议。'
            WHERE id = ? AND model_type = 'PERFORMANCE_OPTIMIZATION' AND deleted = 0
                AND model_code IN ('DEMO-OPT-MODEL-001', 'QWEN2.5-CODER-3B-INSTRUCT')
            """, QWEN_MODEL, QWEN_MODEL_ID);
        jdbcTemplate.update("""
            UPDATE ai_model SET model_name = ?, model_version = 'Qwen2.5-Coder-3B-Instruct',
                provider = 'Qwen', description = 'Qwen2.5-Coder-3B-Instruct 历史配置，任务统一使用当前启用的 Qwen 配置。'
            WHERE id = 1900000000000003006 AND model_code = 'OPT-LLM-2026'
                AND model_type = 'PERFORMANCE_OPTIMIZATION' AND deleted = 0
                AND model_name = '性能优化大模型助手'
            """, QWEN_MODEL);
        jdbcTemplate.update("""
            UPDATE ai_task t JOIN ai_model m ON m.id = ? AND m.deleted = 0
                AND m.model_type = 'PERFORMANCE_OPTIMIZATION'
                AND m.model_code = 'QWEN2.5-CODER-3B-INSTRUCT'
            SET t.model_id = m.id, t.model_name_snapshot = m.model_name
            WHERE t.task_type = 'PERFORMANCE_OPTIMIZATION' AND t.deleted = 0
                AND t.model_id IN (1900000000000003003, 1900000000000003006)
            """, QWEN_MODEL_ID);
        jdbcTemplate.update("""
            UPDATE ai_task SET task_name = SUBSTRING(task_name, 4)
            WHERE task_type = 'PERFORMANCE_OPTIMIZATION' AND task_name LIKE '演示-%' AND deleted = 0
            """);
        jdbcTemplate.update("""
            UPDATE ai_task SET task_code = 'OPT-TASK-001'
            WHERE id = 1900000000000003203 AND task_code = 'DEMO-OPT-TASK-001'
                AND task_type = 'PERFORMANCE_OPTIMIZATION' AND deleted = 0
            """);
        jdbcTemplate.update("""
            UPDATE task_exec_record e JOIN ai_task t ON t.id = e.task_id
            SET e.task_name_snapshot = t.task_name
            WHERE t.task_type = 'PERFORMANCE_OPTIMIZATION' AND t.deleted = 0
                AND e.task_name_snapshot LIKE '演示-%'
            """);
        jdbcTemplate.update("""
            UPDATE opt_report r JOIN ai_task t ON t.id = r.task_id
            SET r.task_name_snapshot = t.task_name
            WHERE t.task_type = 'PERFORMANCE_OPTIMIZATION' AND t.deleted = 0
                AND r.task_name_snapshot LIKE '演示-%'
            """);
        // 修复旧版漏累计的数据；后续由报告保存事务逐条更新。
        jdbcTemplate.update("""
            UPDATE ai_task t SET result_count = (
                SELECT COUNT(*) FROM opt_report r WHERE r.task_id = t.id AND r.deleted = 0)
            WHERE t.task_type = 'PERFORMANCE_OPTIMIZATION' AND t.deleted = 0
            """);
    }
}
