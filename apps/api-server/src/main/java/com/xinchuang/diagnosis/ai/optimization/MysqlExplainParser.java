package com.xinchuang.diagnosis.ai.optimization;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.ArrayList;
import java.util.List;
import org.springframework.stereotype.Component;

@Component
public class MysqlExplainParser {
    private final ObjectMapper objectMapper;

    public MysqlExplainParser(ObjectMapper objectMapper) { this.objectMapper = objectMapper; }

    public MysqlExplainSummary parse(String explainJson) {
        try {
            JsonNode root = objectMapper.readTree(explainJson == null ? "{}" : explainJson);
            MysqlExplainSummary summary = new MysqlExplainSummary();
            visit(root, summary);
            summary.rawJson = explainJson;
            return summary;
        } catch (Exception ex) {
            throw new IllegalArgumentException("MySQL执行计划JSON格式不合法", ex);
        }
    }

    private void visit(JsonNode node, MysqlExplainSummary summary) {
        if (node == null || node.isMissingNode()) return;
        if (node.has("access_type") && summary.accessType == null) summary.accessType = node.path("access_type").asText(null);
        if (node.has("table") && summary.tableName == null) summary.tableName = node.path("table").asText(null);
        if (node.has("rows_examined_per_scan")) summary.rowsExamined = Math.max(summary.rowsExamined, node.path("rows_examined_per_scan").asLong(0));
        if (node.has("rows_examined")) summary.rowsExamined = Math.max(summary.rowsExamined, node.path("rows_examined").asLong(0));
        if (node.has("rows_sent")) summary.rowsSent = Math.max(summary.rowsSent, node.path("rows_sent").asLong(0));
        if (node.has("key") && !node.path("key").isNull()) summary.key = node.path("key").asText(null);
        if (node.has("possible_keys")) {
            node.path("possible_keys").elements().forEachRemaining(item -> summary.possibleKeys.add(item.asText()));
        }
        summary.usingTemporary |= node.path("using_temporary").asBoolean(false);
        summary.usingFilesort |= node.path("using_filesort").asBoolean(false);
        node.fields().forEachRemaining(entry -> visit(entry.getValue(), summary));
    }

    public static final class MysqlExplainSummary {
        private String accessType;
        private String tableName;
        private long rowsExamined;
        private long rowsSent;
        private String key;
        private final List<String> possibleKeys = new ArrayList<>();
        private boolean usingTemporary;
        private boolean usingFilesort;
        private String rawJson;

        public String getAccessType() { return accessType; }
        public String getTableName() { return tableName; }
        public long getRowsExamined() { return rowsExamined; }
        public long getRowsSent() { return rowsSent; }
        public String getKey() { return key; }
        public List<String> getPossibleKeys() { return possibleKeys; }
        public boolean isUsingTemporary() { return usingTemporary; }
        public boolean isUsingFilesort() { return usingFilesort; }
        public String getRawJson() { return rawJson; }
    }
}
