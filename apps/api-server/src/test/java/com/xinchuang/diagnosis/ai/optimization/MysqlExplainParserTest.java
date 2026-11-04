package com.xinchuang.diagnosis.ai.optimization;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class MysqlExplainParserTest {
    @Test
    void parsesMySqlPlanFields() {
        var summary = new MysqlExplainParser(new ObjectMapper()).parse("{\"access_type\":\"ALL\",\"table\":\"orders\",\"rows_examined_per_scan\":12000,\"rows_sent\":10,\"possible_keys\":[\"idx_tenant\"],\"key\":null,\"using_filesort\":true}");
        assertEquals("ALL", summary.getAccessType());
        assertEquals("orders", summary.getTableName());
        assertEquals(12000, summary.getRowsExamined());
        assertEquals(1, summary.getPossibleKeys().size());
        assertTrue(summary.isUsingFilesort());
    }

    @Test
    void rejectsInvalidJson() {
        assertThrows(IllegalArgumentException.class, () -> new MysqlExplainParser(new ObjectMapper()).parse("bad"));
    }
}
