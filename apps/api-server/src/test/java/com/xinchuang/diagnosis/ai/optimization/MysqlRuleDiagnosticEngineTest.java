package com.xinchuang.diagnosis.ai.optimization;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.xinchuang.diagnosis.ai.entity.OptimizationSqlCaptureRecord;
import java.math.BigDecimal;
import java.util.Set;
import java.util.stream.Collectors;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class MysqlRuleDiagnosticEngineTest {
    @Test
    void detectsSlowScanUnusedIndexSelectStarAndFilesort() {
        var capture = new OptimizationSqlCaptureRecord();
        capture.setSqlText("SELECT * FROM orders WHERE tenant_id = ? ORDER BY created_at DESC LIMIT 100000, 50");
        capture.setAvgQueryTimeMs(BigDecimal.valueOf(2500));
        var plan = new MysqlExplainParser(new ObjectMapper()).parse("{\"access_type\":\"ALL\",\"rows_examined_per_scan\":200000,\"rows_sent\":50,\"possible_keys\":[\"idx_tenant\"],\"using_filesort\":true}");
        Set<String> codes = new MysqlRuleDiagnosticEngine().diagnose(capture, plan).stream().map(OptimizationEvidence::diagnosisCode).collect(Collectors.toSet());
        assertTrue(codes.containsAll(Set.of("FULL_SCAN", "INDEX_NOT_USED", "SCAN_AMPLIFICATION", "FILESORT", "SELECT_STAR", "DEEP_PAGINATION", "SLOW_QUERY")));
    }

    @Test
    void doesNotFlagHealthyIndexedQuery() {
        var capture = new OptimizationSqlCaptureRecord();
        capture.setSqlText("SELECT id FROM orders WHERE tenant_id = ? LIMIT 20");
        capture.setAvgQueryTimeMs(BigDecimal.valueOf(20));
        var plan = new MysqlExplainParser(new ObjectMapper()).parse("{\"access_type\":\"range\",\"rows_examined_per_scan\":100,\"rows_sent\":20,\"possible_keys\":[\"idx_tenant\"],\"key\":\"idx_tenant\"}");
        assertTrue(new MysqlRuleDiagnosticEngine().diagnose(capture, plan).isEmpty());
    }
}
