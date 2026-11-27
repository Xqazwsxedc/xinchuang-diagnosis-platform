package com.xinchuang.diagnosis.ai.engine;

import com.xinchuang.diagnosis.ai.entity.AiTask;
import com.xinchuang.diagnosis.ai.entity.TaskExecRecord;
import com.xinchuang.diagnosis.common.exception.BusinessException;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.springframework.dao.DataAccessException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;

/** Reads the fixed SMD demonstration window from the separate AT database. */
@Component
public class AtDemoFaultPredictionInputProvider {
    private static final ZoneId BUSINESS_ZONE = ZoneId.of("Asia/Shanghai");
    private final JdbcTemplate jdbcTemplate;

    public AtDemoFaultPredictionInputProvider(JdbcTemplate jdbcTemplate) {
        this.jdbcTemplate = jdbcTemplate;
    }

    public FaultPredictionInput load(AiTask task, TaskExecRecord execution) {
        if (!"DB_RESOURCE".equals(task.getTargetType()) || task.getTargetId() == null
                || task.getTargetId() != AtDemoConstants.RESOURCE_ID
                || !AtDemoConstants.METRIC_CODE.equals(task.getMetricCodes())) {
            throw new BusinessException("AT模型仅支持指定的分布式数据库演示资源和AT_38D指标");
        }
        if (execution.getInputStartTime() == null || execution.getInputEndTime() == null) {
            throw new BusinessException("AT执行记录缺少演示时间轴");
        }
        StringBuilder query = new StringBuilder("SELECT sample_index");
        for (int feature = 1; feature <= AtDemoConstants.FEATURE_COUNT; feature++) {
            query.append(String.format(", f%02d", feature));
        }
        query.append(" FROM `分布式数据库`.`at_timeseries_sample` ORDER BY sample_index LIMIT 1001");
        List<Map<String, Object>> rows;
        try {
            rows = jdbcTemplate.queryForList(query.toString());
        } catch (DataAccessException exception) {
            throw new BusinessException("AT演示样本库不可用，请先运行演示数据初始化脚本");
        }
        if (rows.size() != AtDemoConstants.SAMPLE_COUNT) {
            throw new BusinessException("AT演示数据必须包含完整的1000条样本");
        }
        Map<String, List<Double>> features = new LinkedHashMap<>();
        for (int feature = 1; feature <= AtDemoConstants.FEATURE_COUNT; feature++) {
            features.put(String.format("f%02d", feature), new ArrayList<>(rows.size()));
        }
        List<Long> timestamps = new ArrayList<>(rows.size());
        long firstTimestamp = execution.getInputStartTime().atZone(BUSINESS_ZONE).toEpochSecond();
        for (int index = 0; index < rows.size(); index++) {
            Map<String, Object> row = rows.get(index);
            Object sampleIndex = row.get("sample_index");
            if (!(sampleIndex instanceof Number) || ((Number) sampleIndex).intValue() != index) {
                throw new BusinessException("AT演示样本序号不连续");
            }
            timestamps.add(firstTimestamp + index * 60L);
            for (Map.Entry<String, List<Double>> feature : features.entrySet()) {
                Object value = row.get(feature.getKey());
                if (!(value instanceof Number) || !Double.isFinite(((Number) value).doubleValue())) {
                    throw new BusinessException("AT演示数据存在缺失或无效的38维特征");
                }
                feature.getValue().add(((Number) value).doubleValue());
            }
        }
        TimeSeriesInferenceRequest request = new TimeSeriesInferenceRequest();
        request.setRequestId("execution-" + execution.getId());
        request.setModelCode(AtDemoConstants.MODEL_CODE);
        request.setTimestamps(timestamps);
        request.setFeatures(features);
        return new FaultPredictionInput(request, execution.getInputStartTime(), execution.getInputEndTime());
    }
}
