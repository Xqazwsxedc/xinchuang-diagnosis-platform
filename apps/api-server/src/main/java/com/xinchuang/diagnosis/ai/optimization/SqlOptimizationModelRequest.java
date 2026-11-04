package com.xinchuang.diagnosis.ai.optimization;

import java.util.List;
import java.util.Map;

public record SqlOptimizationModelRequest(String contractVersion, String requestId, String modelCode,
                                          String dialect, String schemaDdl, List<String> indexes, String sql,
                                          String explain, List<Map<String, Object>> evidence, List<String> constraints,
                                          Integer maxTokens) {
}
