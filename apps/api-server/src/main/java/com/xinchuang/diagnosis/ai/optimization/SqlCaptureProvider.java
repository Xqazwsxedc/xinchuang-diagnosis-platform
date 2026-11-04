package com.xinchuang.diagnosis.ai.optimization;

import com.xinchuang.diagnosis.ai.entity.AiTask;
import com.xinchuang.diagnosis.ai.entity.OptimizationSqlCaptureRecord;
import com.xinchuang.diagnosis.ai.entity.TaskExecRecord;
import java.util.List;

public interface SqlCaptureProvider {
    List<OptimizationSqlCaptureRecord> capture(AiTask task, TaskExecRecord execution);
}
