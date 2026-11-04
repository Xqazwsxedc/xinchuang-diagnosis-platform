package com.xinchuang.diagnosis.ai.optimization;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.baomidou.mybatisplus.core.toolkit.IdWorker;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.xinchuang.diagnosis.ai.entity.OptimizationReport;
import com.xinchuang.diagnosis.ai.entity.OptimizationSqlCaptureRecord;
import com.xinchuang.diagnosis.ai.mapper.OptimizationReportMapper;
import com.xinchuang.diagnosis.common.exception.BusinessException;
import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

@Service
public class PerformanceOptimizationExecutionOrchestrator {
    private static final Logger LOGGER = LoggerFactory.getLogger(PerformanceOptimizationExecutionOrchestrator.class);
    private final PerformanceOptimizationExecutionStateService stateService;
    private final SqlCaptureProvider captureProvider;
    private final MysqlExplainParser explainParser;
    private final MysqlRuleDiagnosticEngine ruleEngine;
    private final OptimizationModelClient modelClient;
    private final OptimizationReportMapper reportMapper;
    private final ObjectMapper objectMapper;

    public PerformanceOptimizationExecutionOrchestrator(PerformanceOptimizationExecutionStateService stateService,
                                                        SqlCaptureProvider captureProvider,
                                                        MysqlExplainParser explainParser,
                                                        MysqlRuleDiagnosticEngine ruleEngine,
                                                        OptimizationModelClient modelClient,
                                                        OptimizationReportMapper reportMapper,
                                                        ObjectMapper objectMapper) {
        this.stateService = stateService;
        this.captureProvider = captureProvider;
        this.explainParser = explainParser;
        this.ruleEngine = ruleEngine;
        this.modelClient = modelClient;
        this.reportMapper = reportMapper;
        this.objectMapper = objectMapper;
    }

    public void execute(Long executionId) {
        PerformanceOptimizationExecutionStateService.ExecutionContext context = stateService.claim(executionId);
        if (context == null) return;
        try {
            List<OptimizationSqlCaptureRecord> captures = captureProvider.capture(context.task(), context.execution());
            int reports = 0;
            for (OptimizationSqlCaptureRecord capture : captures) {
                if (!"CAPTURED".equals(capture.getCollectionStatus())) continue;
                if (reportMapper.selectOne(new LambdaQueryWrapper<OptimizationReport>()
                    .eq(OptimizationReport::getExecutionId, executionId)
                    .eq(OptimizationReport::getCaptureRecordId, capture.getId())) != null) continue;
                reports += diagnoseAndPersist(context, capture);
            }
            stateService.complete(executionId, reports);
        } catch (RuntimeException ex) {
            LOGGER.error("Performance optimization execution {} failed", executionId, ex);
            stateService.fail(executionId, ex.getMessage());
        }
    }

    private int diagnoseAndPersist(PerformanceOptimizationExecutionStateService.ExecutionContext context,
                                   OptimizationSqlCaptureRecord capture) {
        MysqlExplainParser.MysqlExplainSummary plan = explainParser.parse(capture.getExplainJson());
        List<OptimizationEvidence> evidence = ruleEngine.diagnose(capture, plan);
        List<Map<String, Object>> evidenceMaps = evidence.stream().map(OptimizationEvidence::toMap).toList();
        String evidenceJson = writeJson(evidenceMaps);
        SqlOptimizationModelResponse model = null;
        String modelStatus = "SKIPPED";
        try {
            model = modelClient.generate(new SqlOptimizationModelRequest(
                "sql-optimization-1.0", "opt-" + context.execution().getId() + "-" + capture.getId(),
                "Qwen/Qwen2.5-Coder-3B-Instruct", "mysql", schemaDdl(capture.getSchemaContextJson()), List.of(),
                capture.getSqlText(), capture.getExplainJson(), evidenceMaps, List.of("只读 SQL；不得执行任何变更"), 768));
            modelStatus = "SUCCESS";
        } catch (BusinessException ex) {
            modelStatus = "FAILED";
            LOGGER.info("Qwen unavailable for capture {}: {}", capture.getId(), ex.getMessage());
        }
        OptimizationReport report = new OptimizationReport();
        report.setId(IdWorker.getId());
        report.setReportCode("OPT-RUN-" + report.getId());
        report.setTaskId(context.task().getId());
        report.setExecutionId(context.execution().getId());
        report.setTaskNameSnapshot(context.task().getTaskName());
        report.setTargetType(context.task().getTargetType());
        report.setTargetId(context.task().getTargetId());
        report.setTargetNameSnapshot(context.task().getTargetNameSnapshot());
        report.setOptimizationType(model == null ? "SQL_DIAGNOSIS" : model.optimizationType());
        report.setOptimizationProblem(evidence.isEmpty() ? "SQL样本已采集，未命中第一版高风险规则" : evidence.stream().map(OptimizationEvidence::message).collect(Collectors.joining("；")));
        report.setSqlText(capture.getSqlText());
        report.setSqlFingerprint(capture.getSqlFingerprint());
        report.setExecutionPlanJson(capture.getExplainJson());
        report.setSlowSqlMetricsJson(writeJson(slowSqlMetrics(capture)));
        report.setOptimizationContent(model == null ? "规则诊断已完成，Qwen模型当前不可用；请依据规则证据人工确认。" : model.summary() + "。" + model.reasoning());
        report.setConfidence(model == null ? BigDecimal.valueOf(evidence.isEmpty() ? 45 : 72) : BigDecimal.valueOf(model.confidence() * 100));
        report.setProcessStatus("PENDING");
        report.setExecuteResult("本建议未在目标数据库执行，仅基于采集样本和执行计划生成。");
        report.setBeforeMetricsJson(report.getSlowSqlMetricsJson());
        report.setCaptureRecordId(capture.getId());
        report.setDiagnosisCode(evidence.isEmpty() ? "NO_RULE_HIT" : evidence.stream().map(OptimizationEvidence::diagnosisCode).collect(Collectors.joining(",")));
        report.setEvidenceJson(evidenceJson);
        report.setCandidateSql(model == null ? null : model.candidateSql());
        report.setIndexSuggestion(model == null ? null : model.indexSuggestion());
        report.setModelNameSnapshot(model == null ? "Qwen/Qwen2.5-Coder-3B-Instruct" : model.modelCode());
        report.setModelVersionSnapshot(model == null ? null : model.modelVersion());
        report.setModelStatus(modelStatus);
        report.setModelOutputJson(model == null ? null : model.rawOutput());
        report.setVerificationStatus("NOT_RUN");
        reportMapper.insert(report);
        return 1;
    }

    private String schemaDdl(String raw) {
        try {
            JsonNode node = objectMapper.readTree(raw == null ? "{}" : raw);
            return node.path("ddl").asText(raw == null ? "" : raw);
        } catch (Exception ignored) { return raw == null ? "" : raw; }
    }

    private Map<String, Object> slowSqlMetrics(OptimizationSqlCaptureRecord capture) {
        Map<String, Object> metrics = new LinkedHashMap<>();
        metrics.put("avgQueryTimeMs", capture.getAvgQueryTimeMs());
        metrics.put("maxQueryTimeMs", capture.getMaxQueryTimeMs());
        metrics.put("rowsExamined", capture.getRowsExamined());
        metrics.put("rowsSent", capture.getRowsSent());
        metrics.put("execCount", capture.getExecCount());
        return metrics;
    }

    private String writeJson(Object value) {
        try { return objectMapper.writeValueAsString(value); }
        catch (Exception ex) { return "{}"; }
    }
}
