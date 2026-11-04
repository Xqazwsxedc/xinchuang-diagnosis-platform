package com.xinchuang.diagnosis.ai.optimization;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.xinchuang.diagnosis.common.exception.BusinessException;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class QwenOptimizationModelClientTest {
    @Test
    void disabledModelFailsWithoutCallingNetwork() {
        SqlModelProperties properties = new SqlModelProperties();
        properties.setEnabled(false);
        var client = new QwenOptimizationModelClient(properties, new ObjectMapper());
        assertThrows(BusinessException.class, () -> client.generate(new SqlOptimizationModelRequest(
            "sql-optimization-1.0", "r-1", properties.getModelCode(), "mysql", "", List.of(),
            "SELECT 1", "", List.<Map<String, Object>>of(), List.of(), 128)));
    }
}
