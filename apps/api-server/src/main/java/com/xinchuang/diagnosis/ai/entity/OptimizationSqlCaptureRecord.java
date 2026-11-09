package com.xinchuang.diagnosis.ai.entity;

import com.baomidou.mybatisplus.annotation.TableName;
import com.xinchuang.diagnosis.common.entity.BaseEntity;
import java.math.BigDecimal;
import java.time.LocalDateTime;

@TableName("opt_sql_capture_record")
public class OptimizationSqlCaptureRecord extends BaseEntity {
    private Long taskId;
    private Long executionId;
    private Long sampleId;
    private String targetType;
    private Long targetId;
    private String sqlText;
    private String sqlFingerprint;
    private BigDecimal avgQueryTimeMs;
    private BigDecimal maxQueryTimeMs;
    private Long rowsExamined;
    private Long rowsSent;
    private Long execCount;
    private String explainJson;
    private String schemaContextJson;
    private String optimizationContextJson;
    private String collectionStatus;
    private LocalDateTime collectedAt;
    private String errorMessage;

    public Long getTaskId() { return taskId; }
    public void setTaskId(Long value) { taskId = value; }
    public Long getExecutionId() { return executionId; }
    public void setExecutionId(Long value) { executionId = value; }
    public Long getSampleId() { return sampleId; }
    public void setSampleId(Long value) { sampleId = value; }
    public String getTargetType() { return targetType; }
    public void setTargetType(String value) { targetType = value; }
    public Long getTargetId() { return targetId; }
    public void setTargetId(Long value) { targetId = value; }
    public String getSqlText() { return sqlText; }
    public void setSqlText(String value) { sqlText = value; }
    public String getSqlFingerprint() { return sqlFingerprint; }
    public void setSqlFingerprint(String value) { sqlFingerprint = value; }
    public BigDecimal getAvgQueryTimeMs() { return avgQueryTimeMs; }
    public void setAvgQueryTimeMs(BigDecimal value) { avgQueryTimeMs = value; }
    public BigDecimal getMaxQueryTimeMs() { return maxQueryTimeMs; }
    public void setMaxQueryTimeMs(BigDecimal value) { maxQueryTimeMs = value; }
    public Long getRowsExamined() { return rowsExamined; }
    public void setRowsExamined(Long value) { rowsExamined = value; }
    public Long getRowsSent() { return rowsSent; }
    public void setRowsSent(Long value) { rowsSent = value; }
    public Long getExecCount() { return execCount; }
    public void setExecCount(Long value) { execCount = value; }
    public String getExplainJson() { return explainJson; }
    public void setExplainJson(String value) { explainJson = value; }
    public String getSchemaContextJson() { return schemaContextJson; }
    public void setSchemaContextJson(String value) { schemaContextJson = value; }
    public String getOptimizationContextJson() { return optimizationContextJson; }
    public void setOptimizationContextJson(String value) { optimizationContextJson = value; }
    public String getCollectionStatus() { return collectionStatus; }
    public void setCollectionStatus(String value) { collectionStatus = value; }
    public LocalDateTime getCollectedAt() { return collectedAt; }
    public void setCollectedAt(LocalDateTime value) { collectedAt = value; }
    public String getErrorMessage() { return errorMessage; }
    public void setErrorMessage(String value) { errorMessage = value; }
}
