package com.xinchuang.diagnosis.ai.optimization;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.baomidou.mybatisplus.core.toolkit.IdWorker;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.xinchuang.diagnosis.ai.entity.AiTask;
import com.xinchuang.diagnosis.ai.entity.OptimizationSqlCaptureRecord;
import com.xinchuang.diagnosis.ai.entity.OptimizationSqlSample;
import com.xinchuang.diagnosis.ai.entity.TaskExecRecord;
import com.xinchuang.diagnosis.ai.mapper.OptimizationSqlCaptureRecordMapper;
import com.xinchuang.diagnosis.ai.mapper.OptimizationSqlSampleMapper;
import com.xinchuang.diagnosis.common.exception.BusinessException;
import java.time.LocalDateTime;
import java.util.List;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.util.StringUtils;

@Component
public class SeededSqlCaptureProvider implements SqlCaptureProvider {
    private final OptimizationSqlSampleMapper sampleMapper;
    private final OptimizationSqlCaptureRecordMapper captureMapper;
    private final ObjectMapper objectMapper;

    public SeededSqlCaptureProvider(OptimizationSqlSampleMapper sampleMapper,
                                    OptimizationSqlCaptureRecordMapper captureMapper,
                                    ObjectMapper objectMapper) {
        this.sampleMapper = sampleMapper;
        this.captureMapper = captureMapper;
        this.objectMapper = objectMapper;
    }

    @Override
    @Transactional(rollbackFor = Exception.class)
    public List<OptimizationSqlCaptureRecord> capture(AiTask task, TaskExecRecord execution) {
        if (!"DB_RESOURCE".equals(task.getTargetType())) {
            throw new BusinessException("第一版 SQL 性能优化仅支持分布式数据库对象");
        }
        List<OptimizationSqlSample> samples = sampleMapper.selectList(new LambdaQueryWrapper<OptimizationSqlSample>()
            .eq(OptimizationSqlSample::getTargetType, task.getTargetType())
            .eq(OptimizationSqlSample::getTargetId, task.getTargetId())
            .eq(OptimizationSqlSample::getEnabled, 1)
            .orderByDesc(OptimizationSqlSample::getAvgQueryTimeMs));
        if (samples.isEmpty()) throw new BusinessException("NO_SQL_SAMPLE：当前目标没有可采集的 SQL 样本");
        List<OptimizationSqlCaptureRecord> result = new java.util.ArrayList<>();
        for (OptimizationSqlSample sample : samples) {
            OptimizationSqlCaptureRecord existing = captureMapper.selectOne(new LambdaQueryWrapper<OptimizationSqlCaptureRecord>()
                .eq(OptimizationSqlCaptureRecord::getExecutionId, execution.getId())
                .eq(OptimizationSqlCaptureRecord::getSampleId, sample.getId()));
            if (existing != null) {
                result.add(existing);
                continue;
            }
            OptimizationSqlCaptureRecord capture = new OptimizationSqlCaptureRecord();
            capture.setId(IdWorker.getId());
            capture.setTaskId(task.getId());
            capture.setExecutionId(execution.getId());
            capture.setSampleId(sample.getId());
            capture.setTargetType(sample.getTargetType());
            capture.setTargetId(sample.getTargetId());
            capture.setSqlText(sample.getSqlText());
            capture.setSqlFingerprint(sample.getSqlFingerprint());
            capture.setAvgQueryTimeMs(sample.getAvgQueryTimeMs());
            capture.setMaxQueryTimeMs(sample.getMaxQueryTimeMs());
            capture.setRowsExamined(sample.getRowsExamined());
            capture.setRowsSent(sample.getRowsSent());
            capture.setExecCount(sample.getExecCount());
            capture.setExplainJson(sample.getExplainJson());
            capture.setSchemaContextJson(sample.getSchemaContextJson());
            capture.setOptimizationContextJson(sample.getOptimizationContextJson());
            capture.setCollectionStatus("CAPTURED");
            capture.setCollectedAt(LocalDateTime.now());
            captureMapper.insert(capture);
            result.add(capture);
        }
        return result;
    }
}
