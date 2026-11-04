package com.xinchuang.diagnosis.ai.optimization;

import com.xinchuang.diagnosis.ai.entity.OptimizationSqlCaptureRecord;
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.springframework.stereotype.Component;

@Component
public class MysqlRuleDiagnosticEngine {
    private static final String VERSION = "mysql-rules-1.0";
    private static final Pattern SELECT_STAR = Pattern.compile("\\bSELECT\\s+\\*", Pattern.CASE_INSENSITIVE);
    private static final Pattern LIMIT_OFFSET = Pattern.compile("\\bLIMIT\\s+(\\d+)\\s*,\\s*(\\d+)", Pattern.CASE_INSENSITIVE);
    private static final Pattern OFFSET = Pattern.compile("\\bOFFSET\\s+(\\d+)", Pattern.CASE_INSENSITIVE);
    private static final Pattern FUNCTION_COLUMN = Pattern.compile("\\b(?:DATE|YEAR|MONTH|LOWER|UPPER|CAST|CONVERT)\\s*\\(", Pattern.CASE_INSENSITIVE);

    public List<OptimizationEvidence> diagnose(OptimizationSqlCaptureRecord capture, MysqlExplainParser.MysqlExplainSummary plan) {
        List<OptimizationEvidence> results = new ArrayList<>();
        if ("ALL".equalsIgnoreCase(plan.getAccessType()) && plan.getRowsExamined() >= 10000) {
            results.add(new OptimizationEvidence("FULL_SCAN", "HIGH", "查询执行计划为全表扫描且扫描行数较高", "$.access_type", plan.getAccessType(), VERSION));
        }
        if (!plan.getPossibleKeys().isEmpty() && (plan.getKey() == null || plan.getKey().isBlank())) {
            results.add(new OptimizationEvidence("INDEX_NOT_USED", "HIGH", "存在候选索引但本次执行未命中", "$.possible_keys", plan.getPossibleKeys(), VERSION));
        }
        long sent = Math.max(1, plan.getRowsSent() > 0 ? plan.getRowsSent() : value(capture.getRowsSent()));
        long examined = Math.max(0, plan.getRowsExamined() > 0 ? plan.getRowsExamined() : value(capture.getRowsExamined()));
        if (examined >= sent * 100L && examined >= 10000) {
            results.add(new OptimizationEvidence("SCAN_AMPLIFICATION", "HIGH", "扫描行数明显高于返回行数", "$.rows_examined/rows_sent", examined + "/" + sent, VERSION));
        }
        if (plan.isUsingTemporary()) results.add(new OptimizationEvidence("TEMP_TABLE", "MEDIUM", "执行计划使用临时表", "$.using_temporary", true, VERSION));
        if (plan.isUsingFilesort()) results.add(new OptimizationEvidence("FILESORT", "MEDIUM", "执行计划使用文件排序", "$.using_filesort", true, VERSION));
        String sql = capture.getSqlText() == null ? "" : capture.getSqlText();
        if (SELECT_STAR.matcher(sql).find()) results.add(new OptimizationEvidence("SELECT_STAR", "LOW", "查询返回了表的全部列", "sql.select", "*", VERSION));
        Matcher limit = LIMIT_OFFSET.matcher(sql);
        Matcher offset = OFFSET.matcher(sql);
        long pageOffset = limit.find() ? Long.parseLong(limit.group(1)) : (offset.find() ? Long.parseLong(offset.group(1)) : 0);
        if (pageOffset >= 10000) results.add(new OptimizationEvidence("DEEP_PAGINATION", "MEDIUM", "分页偏移量较大，建议使用游标分页", "sql.limit.offset", pageOffset, VERSION));
        if (FUNCTION_COLUMN.matcher(sql).find()) results.add(new OptimizationEvidence("FUNCTION_ON_INDEX_COLUMN", "MEDIUM", "过滤条件可能对索引列使用函数", "sql.functions", true, VERSION));
        BigDecimal avg = capture.getAvgQueryTimeMs();
        if (avg != null && avg.compareTo(BigDecimal.valueOf(1000)) >= 0) results.add(new OptimizationEvidence("SLOW_QUERY", "HIGH", "平均执行耗时超过第一版阈值", "metrics.avg_query_time_ms", avg, VERSION));
        return results;
    }

    private long value(Long value) { return value == null ? 0 : value; }
}
