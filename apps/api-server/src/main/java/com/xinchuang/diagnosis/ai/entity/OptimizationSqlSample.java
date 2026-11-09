package com.xinchuang.diagnosis.ai.entity;

import com.baomidou.mybatisplus.annotation.TableName;
import com.xinchuang.diagnosis.common.entity.BaseEntity;
import java.math.BigDecimal;
import java.time.LocalDateTime;

@TableName("opt_sql_sample")
public class OptimizationSqlSample extends BaseEntity {
    private String targetType;
    private Long targetId;
    private String targetNameSnapshot;
    private String databaseType;
    private String databaseName;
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
    private String sourceType;
    private LocalDateTime sampleWindowStart;
    private LocalDateTime sampleWindowEnd;
    private Integer enabled;

    public String getTargetType() { return targetType; }
    public void setTargetType(String value) { targetType = value; }
    public Long getTargetId() { return targetId; }
    public void setTargetId(Long value) { targetId = value; }
    public String getTargetNameSnapshot() { return targetNameSnapshot; }
    public void setTargetNameSnapshot(String value) { targetNameSnapshot = value; }
    public String getDatabaseType() { return databaseType; }
    public void setDatabaseType(String value) { databaseType = value; }
    public String getDatabaseName() { return databaseName; }
    public void setDatabaseName(String value) { databaseName = value; }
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
    public String getSourceType() { return sourceType; }
    public void setSourceType(String value) { sourceType = value; }
    public LocalDateTime getSampleWindowStart() { return sampleWindowStart; }
    public void setSampleWindowStart(LocalDateTime value) { sampleWindowStart = value; }
    public LocalDateTime getSampleWindowEnd() { return sampleWindowEnd; }
    public void setSampleWindowEnd(LocalDateTime value) { sampleWindowEnd = value; }
    public Integer getEnabled() { return enabled; }
    public void setEnabled(Integer value) { enabled = value; }
}
