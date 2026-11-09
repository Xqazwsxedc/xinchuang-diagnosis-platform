package com.xinchuang.diagnosis.ai.optimization;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.xinchuang.diagnosis.ai.entity.AiTask;
import com.xinchuang.diagnosis.ai.entity.OptimizationReport;
import com.xinchuang.diagnosis.ai.entity.OptimizationSqlCaptureRecord;
import com.xinchuang.diagnosis.ai.entity.TaskExecRecord;
import com.xinchuang.diagnosis.ai.mapper.OptimizationReportMapper;
import java.math.BigDecimal;
import java.util.List;
import org.mockito.ArgumentCaptor;
import org.junit.jupiter.api.Test;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;
import static org.junit.jupiter.api.Assertions.*;

class PerformanceOptimizationExecutionOrchestratorTest {
    @Test
    void modelFailureStillPersistsRuleReportAndCompletesExecution() {
        var state = mock(PerformanceOptimizationExecutionStateService.class);
        var provider = mock(SqlCaptureProvider.class);
        var parser = new MysqlExplainParser(new ObjectMapper());
        var rules = new MysqlRuleDiagnosticEngine();
        var model = mock(OptimizationModelClient.class);
        var reports = mock(OptimizationReportMapper.class);
        var task = new AiTask(); task.setId(1L); task.setTaskType("PERFORMANCE_OPTIMIZATION"); task.setTaskName("任务"); task.setTargetType("DB_RESOURCE"); task.setTargetId(2L); task.setTargetNameSnapshot("数据库");
        var execution = new TaskExecRecord(); execution.setId(3L); execution.setTaskId(1L); execution.setTaskType("PERFORMANCE_OPTIMIZATION");
        var capture = new OptimizationSqlCaptureRecord(); capture.setId(4L); capture.setTaskId(1L); capture.setExecutionId(3L); capture.setCollectionStatus("CAPTURED"); capture.setTargetType("DB_RESOURCE"); capture.setTargetId(2L); capture.setSqlText("SELECT * FROM orders"); capture.setSqlFingerprint("fp"); capture.setAvgQueryTimeMs(BigDecimal.valueOf(2000)); capture.setRowsExamined(100000L); capture.setRowsSent(10L); capture.setExplainJson("{\"access_type\":\"ALL\",\"rows_examined_per_scan\":100000,\"rows_sent\":10}"); capture.setSchemaContextJson("{\"ddl\":\"CREATE TABLE orders (id INT);\"}");
        when(state.claim(3L)).thenReturn(new PerformanceOptimizationExecutionStateService.ExecutionContext(task, execution));
        when(provider.capture(task, execution)).thenReturn(List.of(capture));
        when(reports.selectOne(any())).thenReturn(null);
        when(model.generate(any())).thenThrow(new com.xinchuang.diagnosis.common.exception.BusinessException(503, "模型不可用"));
        var orchestrator = new PerformanceOptimizationExecutionOrchestrator(state, provider, parser, rules, model, reports, new ObjectMapper());

        orchestrator.execute(3L);

        var reportCaptor = ArgumentCaptor.forClass(OptimizationReport.class);
        verify(state).saveReport(reportCaptor.capture());
        verify(state).complete(3L);
        assertEquals("FAILED", reportCaptor.getValue().getModelStatus());
        assertTrue(reportCaptor.getValue().getOptimizationContent().contains("模型服务不可用"));
    }

    @Test
    void rejectedModelCandidateIsReportedAsValidationFallback() {
        var state = mock(PerformanceOptimizationExecutionStateService.class);
        var provider = mock(SqlCaptureProvider.class);
        var parser = new MysqlExplainParser(new ObjectMapper());
        var rules = new MysqlRuleDiagnosticEngine();
        var model = mock(OptimizationModelClient.class);
        var reports = mock(OptimizationReportMapper.class);
        var task = new AiTask(); task.setId(1L); task.setTaskType("PERFORMANCE_OPTIMIZATION"); task.setTaskName("任务"); task.setTargetType("DB_RESOURCE"); task.setTargetId(2L); task.setTargetNameSnapshot("数据库");
        var execution = new TaskExecRecord(); execution.setId(3L); execution.setTaskId(1L); execution.setTaskType("PERFORMANCE_OPTIMIZATION");
        var capture = new OptimizationSqlCaptureRecord(); capture.setId(4L); capture.setTaskId(1L); capture.setExecutionId(3L); capture.setCollectionStatus("CAPTURED"); capture.setTargetType("DB_RESOURCE"); capture.setTargetId(2L); capture.setSqlText("SELECT * FROM orders ORDER BY id"); capture.setSqlFingerprint("fp"); capture.setAvgQueryTimeMs(BigDecimal.valueOf(2000)); capture.setRowsExamined(100000L); capture.setRowsSent(10L); capture.setExplainJson("{\"access_type\":\"ALL\",\"rows_examined_per_scan\":100000,\"rows_sent\":10}"); capture.setSchemaContextJson("{\"ddl\":\"CREATE TABLE orders (id INT);\"}");
        when(state.claim(3L)).thenReturn(new PerformanceOptimizationExecutionStateService.ExecutionContext(task, execution));
        when(provider.capture(task, execution)).thenReturn(List.of(capture));
        when(reports.selectOne(any())).thenReturn(null);
        when(model.generate(any())).thenThrow(new com.xinchuang.diagnosis.common.exception.BusinessException(503,
            "Qwen 模型调用失败：模型未返回通过校验的只读 SQL：候选删除了 ORDER BY"));
        var orchestrator = new PerformanceOptimizationExecutionOrchestrator(state, provider, parser, rules, model, reports, new ObjectMapper());

        orchestrator.execute(3L);

        var reportCaptor = ArgumentCaptor.forClass(OptimizationReport.class);
        verify(state).saveReport(reportCaptor.capture());
        verify(state).complete(3L);
        assertEquals("FALLBACK_VALIDATION", reportCaptor.getValue().getModelStatus());
        assertTrue(reportCaptor.getValue().getOptimizationContent().contains("Qwen 已完成推理"));
        assertTrue(reportCaptor.getValue().getOptimizationContent().contains("ORDER BY"));
    }
}
