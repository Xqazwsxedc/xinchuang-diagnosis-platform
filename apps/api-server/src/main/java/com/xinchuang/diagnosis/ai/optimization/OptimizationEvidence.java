package com.xinchuang.diagnosis.ai.optimization;

import java.util.LinkedHashMap;
import java.util.Map;

public record OptimizationEvidence(String diagnosisCode, String level, String message, String evidencePath, Object evidenceValue, String ruleVersion) {
    public Map<String, Object> toMap() {
        Map<String, Object> value = new LinkedHashMap<>();
        value.put("diagnosisCode", diagnosisCode);
        value.put("level", level);
        value.put("message", message);
        value.put("evidencePath", evidencePath);
        value.put("evidenceValue", evidenceValue);
        value.put("ruleVersion", ruleVersion);
        return value;
    }
}
