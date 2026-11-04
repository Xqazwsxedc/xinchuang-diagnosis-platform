package com.xinchuang.diagnosis.ai.optimization;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class OptimizationSqlSchemaContractTest {
    @Test
    void schemaContainsOptimizationCaptureTablesAndReportEvidence() throws Exception {
        String schema = Files.readString(Path.of("src/main/resources/schema.sql"), StandardCharsets.UTF_8);
        assertTrue(schema.contains("CREATE TABLE IF NOT EXISTS opt_sql_sample"));
        assertTrue(schema.contains("CREATE TABLE IF NOT EXISTS opt_sql_capture_record"));
        assertTrue(schema.contains("uk_opt_capture_execution_sample"));
        assertTrue(schema.contains("evidence_json"));
        assertTrue(schema.contains("candidate_sql"));
    }
}
