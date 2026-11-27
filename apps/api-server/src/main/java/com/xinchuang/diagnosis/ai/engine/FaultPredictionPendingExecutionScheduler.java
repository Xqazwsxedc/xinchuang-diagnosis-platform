package com.xinchuang.diagnosis.ai.engine;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.xinchuang.diagnosis.ai.entity.TaskExecRecord;
import com.xinchuang.diagnosis.ai.mapper.TaskExecRecordMapper;
import java.time.LocalDateTime;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class FaultPredictionPendingExecutionScheduler {
    private static final String AT_TASK_IDS = "SELECT t.id FROM ai_task t JOIN ai_model m ON m.id=t.model_id "
        + "WHERE m.model_code='anomaly-transformer-smd'";
    private final TaskExecRecordMapper executionMapper;
    private final FaultPredictionExecutionDispatcher dispatcher;

    public FaultPredictionPendingExecutionScheduler(TaskExecRecordMapper executionMapper,
                                                     FaultPredictionExecutionDispatcher dispatcher) {
        this.executionMapper = executionMapper;
        this.dispatcher = dispatcher;
    }

    @Scheduled(initialDelayString = "${ai.engine.pending-scan-initial-delay-ms:10000}",
        fixedDelayString = "${ai.engine.pending-scan-delay-ms:30000}")
    public void dispatchPending() {
        // AT has a bounded execution lifetime; never requeue an in-flight long inference.
        executionMapper.update(null, new com.baomidou.mybatisplus.core.conditions.update.LambdaUpdateWrapper<TaskExecRecord>()
            .eq(TaskExecRecord::getTaskType, "FAULT_PREDICTION")
            .inSql(TaskExecRecord::getTaskId, AT_TASK_IDS)
            .in(TaskExecRecord::getExecutionStatus, "PENDING", "RUNNING")
            .lt(TaskExecRecord::getStartTime, LocalDateTime.now().minusMinutes(AtDemoConstants.EXECUTION_TIMEOUT_MINUTES))
            .set(TaskExecRecord::getExecutionStatus, "FAILED")
            .set(TaskExecRecord::getResultCount, 0)
            .set(TaskExecRecord::getEndTime, LocalDateTime.now())
            .set(TaskExecRecord::getErrorMessage, AtDemoConstants.TIMEOUT_MESSAGE));
        executionMapper.update(null, new com.baomidou.mybatisplus.core.conditions.update.LambdaUpdateWrapper<TaskExecRecord>()
            .eq(TaskExecRecord::getTaskType, "FAULT_PREDICTION")
            .eq(TaskExecRecord::getExecutionStatus, "RUNNING")
            .notInSql(TaskExecRecord::getTaskId, AT_TASK_IDS)
            .isNotNull(TaskExecRecord::getInputStartTime)
            .lt(TaskExecRecord::getUpdatedAt, LocalDateTime.now().minusMinutes(5))
            .set(TaskExecRecord::getExecutionStatus, "PENDING")
            .set(TaskExecRecord::getErrorMessage, "检测进程中断，任务已重新排队"));
        executionMapper.selectPage(new Page<>(1, 20), new LambdaQueryWrapper<TaskExecRecord>()
                .eq(TaskExecRecord::getTaskType, "FAULT_PREDICTION")
                .eq(TaskExecRecord::getExecutionStatus, "PENDING")
                .isNotNull(TaskExecRecord::getInputStartTime)
                .orderByAsc(TaskExecRecord::getStartTime))
            .getRecords().forEach(record -> dispatcher.submit(record.getId()));
    }
}
