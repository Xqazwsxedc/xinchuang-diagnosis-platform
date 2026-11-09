package com.xinchuang.diagnosis.ai.optimization;

import java.util.List;
import java.util.Map;

public record SqlOptimizationModelRequest(String contractVersion, String requestId, String modelCode,
                                          String dialect, String schemaDdl, List<String> indexes, String sql,
                                          String explain, List<Map<String, Object>> evidence, List<String> constraints,
                                          Map<String, Object> optimizationContext, Integer maxTokens) {
    public SqlOptimizationModelRequest(String contractVersion, String requestId, String modelCode,
                                       String dialect, String schemaDdl, List<String> indexes, String sql,
                                       String explain, List<Map<String, Object>> evidence, List<String> constraints,
                                       Integer maxTokens) {
        this(contractVersion, requestId, modelCode, dialect, schemaDdl, indexes, sql, explain, evidence,
            constraints, Map.of(), maxTokens);
    }
}
