package com.xinchuang.diagnosis.ai.optimization;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.baomidou.mybatisplus.core.conditions.update.LambdaUpdateWrapper;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.xinchuang.diagnosis.ai.entity.TaskExecRecord;
import com.xinchuang.diagnosis.ai.mapper.TaskExecRecordMapper;
import java.time.LocalDateTime;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class PerformanceOptimizationPendingExecutionScheduler {
    private final TaskExecRecordMapper executionMapper;
    private final PerformanceOptimizationExecutionDispatcher dispatcher;

    public PerformanceOptimizationPendingExecutionScheduler(TaskExecRecordMapper executionMapper, PerformanceOptimizationExecutionDispatcher dispatcher) {
        this.executionMapper = executionMapper;
        this.dispatcher = dispatcher;
    }

    @Scheduled(initialDelayString = "${ai.engine.pending-scan-initial-delay-ms:10000}", fixedDelayString = "${ai.engine.pending-scan-delay-ms:30000}")
    public void dispatchPending() {
        executionMapper.update(null, new LambdaUpdateWrapper<TaskExecRecord>()
            .eq(TaskExecRecord::getTaskType, "PERFORMANCE_OPTIMIZATION")
            .eq(TaskExecRecord::getExecutionStatus, "RUNNING")
            .lt(TaskExecRecord::getUpdatedAt, LocalDateTime.now().minusMinutes(5))
            .set(TaskExecRecord::getExecutionStatus, "PENDING")
            .set(TaskExecRecord::getErrorMessage, "检测进程中断，任务已重新排队"));
        executionMapper.selectPage(new Page<>(1, 20), new LambdaQueryWrapper<TaskExecRecord>()
            .eq(TaskExecRecord::getTaskType, "PERFORMANCE_OPTIMIZATION")
            .eq(TaskExecRecord::getExecutionStatus, "PENDING")
            .orderByAsc(TaskExecRecord::getStartTime)).getRecords().forEach(item -> dispatcher.submit(item.getId()));
    }
}
