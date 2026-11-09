package com.xinchuang.diagnosis.ai.optimization;

import java.util.List;
import java.util.Map;

public record SqlOptimizationModelResponse(String contractVersion, String requestId, String modelCode,
                                           String modelVersion, String summary, String optimizationType,
                                           String candidateSql, String indexSuggestion, String risk, String reasoning,
                                           Double confidence, Map<String, Object> validation, List<String> requiredParams,
                                           String modelStatus, String rawOutput) {
}
