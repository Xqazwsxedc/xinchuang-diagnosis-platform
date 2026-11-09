package com.xinchuang.diagnosis.ai.optimization;

import com.baomidou.mybatisplus.core.MybatisConfiguration;
import com.baomidou.mybatisplus.core.metadata.TableInfoHelper;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.xinchuang.diagnosis.ai.entity.AiTask;
import com.xinchuang.diagnosis.ai.entity.OptimizationReport;
import com.xinchuang.diagnosis.ai.entity.OptimizationSqlCaptureRecord;
import com.xinchuang.diagnosis.ai.entity.TaskExecRecord;
import com.xinchuang.diagnosis.ai.mapper.AiTaskMapper;
import com.xinchuang.diagnosis.ai.mapper.OptimizationReportMapper;
import com.xinchuang.diagnosis.ai.mapper.TaskExecRecordMapper;
import java.util.List;
import com.baomidou.mybatisplus.core.conditions.update.LambdaUpdateWrapper;
import org.mockito.ArgumentCaptor;
import org.apache.ibatis.builder.MapperBuilderAssistant;
import org.junit.jupiter.api.Test;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;
import static org.junit.jupiter.api.Assertions.*;

class PerformanceOptimizationResultCountTest {
    @Test
    void increasesTaskCountAsSoonAsEachReportIsSaved() {
        for (Class<?> entity : List.of(AiTask.class, TaskExecRecord.class, OptimizationReport.class)) {
            TableInfoHelper.initTableInfo(new MapperBuilderAssistant(new MybatisConfiguration(), "test"), entity);
        }
        var executions = mock(TaskExecRecordMapper.class);
        var tasks = mock(AiTaskMapper.class);
        var reports = mock(OptimizationReportMapper.class);
        var state = new PerformanceOptimizationExecutionStateService(executions, tasks, reports);
        var task = new AiTask();
        task.setId(1L); task.setTaskType("PERFORMANCE_OPTIMIZATION"); task.setTaskName("性能优化任务");
        var execution = new TaskExecRecord();
        execution.setId(2L); execution.setTaskId(1L); execution.setExecutionStatus("RUNNING");
        execution.setTaskType("PERFORMANCE_OPTIMIZATION");
        when(executions.update(any(), any())).thenReturn(1);
        when(executions.selectById(2L)).thenReturn(execution);
        when(executions.selectOne(any())).thenReturn(execution);
        when(tasks.selectById(1L)).thenReturn(task);
        var capture = new OptimizationSqlCaptureRecord();
        capture.setId(3L); capture.setCollectionStatus("CAPTURED");
        capture.setSqlText("SELECT id FROM orders"); capture.setExplainJson("{}");
        var provider = mock(SqlCaptureProvider.class);
        when(provider.capture(task, execution)).thenReturn(List.of(capture));
        var model = mock(OptimizationModelClient.class);
        when(model.generate(any())).thenThrow(new com.xinchuang.diagnosis.common.exception.BusinessException(503, "模型不可用"));
        var json = new ObjectMapper();
        var orchestrator = new PerformanceOptimizationExecutionOrchestrator(state, provider,
            new MysqlExplainParser(json), new MysqlRuleDiagnosticEngine(), model, reports, json);

        orchestrator.execute(2L);

        var order = inOrder(reports, tasks, executions);
        order.verify(reports).insert(any(OptimizationReport.class));
        order.verify(tasks).update(any(), any());
        ArgumentCaptor<LambdaUpdateWrapper<AiTask>> counter = ArgumentCaptor.forClass(LambdaUpdateWrapper.class);
        verify(tasks, times(1)).update(any(), counter.capture());
        assertEquals("result_count = COALESCE(result_count, 0) + 1", counter.getValue().getSqlSet());
    }

    @Test
    void savingTheSameCaptureAgainDoesNotIncreaseCounts() {
        var executions = mock(TaskExecRecordMapper.class);
        var tasks = mock(AiTaskMapper.class);
        var reports = mock(OptimizationReportMapper.class);
        var state = new PerformanceOptimizationExecutionStateService(executions, tasks, reports);
        var execution = new TaskExecRecord();
        execution.setId(2L); execution.setTaskId(1L);
        when(executions.selectOne(any())).thenReturn(execution);
        when(reports.selectCount(any())).thenReturn(1L);
        var report = new OptimizationReport();
        report.setExecutionId(2L); report.setCaptureRecordId(3L);

        state.saveReport(report);

        verify(reports, never()).insert(any(OptimizationReport.class));
        verify(tasks, never()).update(any(), any());
        verify(executions, never()).update(any(), any());
    }
}
