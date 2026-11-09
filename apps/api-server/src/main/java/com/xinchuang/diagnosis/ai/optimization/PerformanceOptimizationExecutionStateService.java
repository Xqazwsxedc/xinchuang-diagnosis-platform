package com.xinchuang.diagnosis.ai.optimization;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.baomidou.mybatisplus.core.conditions.update.LambdaUpdateWrapper;
import com.xinchuang.diagnosis.ai.entity.AiTask;
import com.xinchuang.diagnosis.ai.entity.OptimizationReport;
import com.xinchuang.diagnosis.ai.entity.TaskExecRecord;
import com.xinchuang.diagnosis.ai.mapper.AiTaskMapper;
import com.xinchuang.diagnosis.ai.mapper.OptimizationReportMapper;
import com.xinchuang.diagnosis.ai.mapper.TaskExecRecordMapper;
import java.time.LocalDateTime;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PerformanceOptimizationExecutionStateService {
    private static final String TASK_TYPE = "PERFORMANCE_OPTIMIZATION";
    private final TaskExecRecordMapper executionMapper;
    private final AiTaskMapper taskMapper;
    private final OptimizationReportMapper reportMapper;

    public PerformanceOptimizationExecutionStateService(TaskExecRecordMapper executionMapper, AiTaskMapper taskMapper,
                                                         OptimizationReportMapper reportMapper) {
        this.executionMapper = executionMapper;
        this.taskMapper = taskMapper;
        this.reportMapper = reportMapper;
    }

    @Transactional(rollbackFor = Exception.class)
    public ExecutionContext claim(Long executionId) {
        int updated = executionMapper.update(null, new LambdaUpdateWrapper<TaskExecRecord>()
            .eq(TaskExecRecord::getId, executionId)
            .eq(TaskExecRecord::getTaskType, TASK_TYPE)
            .eq(TaskExecRecord::getExecutionStatus, "PENDING")
            .set(TaskExecRecord::getExecutionStatus, "RUNNING")
            .set(TaskExecRecord::getErrorMessage, null));
        if (updated == 0) return null;
        TaskExecRecord execution = executionMapper.selectById(executionId);
        if (execution == null) return null;
        AiTask task = taskMapper.selectById(execution.getTaskId());
        if (task == null || !TASK_TYPE.equals(task.getTaskType())) return null;
        return new ExecutionContext(task, execution);
    }

    @Transactional(rollbackFor = Exception.class)
    public void saveReport(OptimizationReport report) {
        // 推理在事务外执行，仅在保存建议和更新计数时锁定执行记录。
        TaskExecRecord execution = executionMapper.selectOne(new LambdaQueryWrapper<TaskExecRecord>()
            .eq(TaskExecRecord::getId, report.getExecutionId())
            .eq(TaskExecRecord::getTaskType, TASK_TYPE)
            .eq(TaskExecRecord::getExecutionStatus, "RUNNING")
            .last("FOR UPDATE"));
        if (execution == null) throw new IllegalStateException("性能优化执行已结束，无法保存建议");
        if (reportMapper.selectCount(new LambdaQueryWrapper<OptimizationReport>()
            .eq(OptimizationReport::getExecutionId, report.getExecutionId())
            .eq(OptimizationReport::getCaptureRecordId, report.getCaptureRecordId())) > 0) return;
        report.setTaskId(execution.getTaskId());
        reportMapper.insert(report);
        taskMapper.update(null, new LambdaUpdateWrapper<AiTask>()
            .eq(AiTask::getId, execution.getTaskId())
            .eq(AiTask::getTaskType, TASK_TYPE)
            .setSql("result_count = COALESCE(result_count, 0) + 1"));
        executionMapper.update(null, new LambdaUpdateWrapper<TaskExecRecord>()
            .eq(TaskExecRecord::getId, execution.getId())
            .setSql("result_count = COALESCE(result_count, 0) + 1"));
    }

    @Transactional(rollbackFor = Exception.class)
    public void complete(Long executionId) {
        executionMapper.update(null, new LambdaUpdateWrapper<TaskExecRecord>()
            .eq(TaskExecRecord::getId, executionId)
            .eq(TaskExecRecord::getExecutionStatus, "RUNNING")
            .set(TaskExecRecord::getExecutionStatus, "SUCCESS")
            .set(TaskExecRecord::getEndTime, LocalDateTime.now()));
    }

    @Transactional(rollbackFor = Exception.class)
    public void fail(Long executionId, String message) {
        String safe = message == null ? "性能优化执行失败" : message.replaceAll("(?i)(password|jdbc:[^\\s]+)", "[REDACTED]");
        executionMapper.update(null, new LambdaUpdateWrapper<TaskExecRecord>()
            .eq(TaskExecRecord::getId, executionId)
            .in(TaskExecRecord::getExecutionStatus, "PENDING", "RUNNING")
            .set(TaskExecRecord::getExecutionStatus, "FAILED")
            .set(TaskExecRecord::getEndTime, LocalDateTime.now())
            .set(TaskExecRecord::getErrorMessage, safe.substring(0, Math.min(500, safe.length()))));
    }

    public record ExecutionContext(AiTask task, TaskExecRecord execution) {}
}
