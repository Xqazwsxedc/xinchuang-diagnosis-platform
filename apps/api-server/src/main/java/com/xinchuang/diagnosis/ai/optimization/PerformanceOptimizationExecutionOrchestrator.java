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
import java.util.regex.Matcher;
import java.util.regex.Pattern;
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
            for (OptimizationSqlCaptureRecord capture : captures) {
                if (!"CAPTURED".equals(capture.getCollectionStatus())) continue;
                if (reportMapper.selectOne(new LambdaQueryWrapper<OptimizationReport>()
                    .eq(OptimizationReport::getExecutionId, executionId)
                    .eq(OptimizationReport::getCaptureRecordId, capture.getId())) != null) continue;
                diagnoseAndPersist(context, capture);
            }
            stateService.complete(executionId);
        } catch (RuntimeException ex) {
            LOGGER.error("Performance optimization execution {} failed", executionId, ex);
            stateService.fail(executionId, ex.getMessage());
        }
    }

    private void diagnoseAndPersist(PerformanceOptimizationExecutionStateService.ExecutionContext context,
                                   OptimizationSqlCaptureRecord capture) {
        MysqlExplainParser.MysqlExplainSummary plan = explainParser.parse(capture.getExplainJson());
        List<OptimizationEvidence> evidence = ruleEngine.diagnose(capture, plan);
        List<Map<String, Object>> evidenceMaps = evidence.stream().map(OptimizationEvidence::toMap).toList();
        Map<String, Object> optimizationContext = readJsonMap(capture.getOptimizationContextJson());
        optimizationContext.put("slowSqlMetrics", slowSqlMetrics(capture));
        Map<String, Object> evidencePayload = new LinkedHashMap<>();
        evidencePayload.put("initialConditions", optimizationContext);
        evidencePayload.put("ruleEvidence", evidenceMaps);
        String evidenceJson = writeJson(evidencePayload);
        SqlOptimizationModelResponse model = null;
        String modelStatus = "SKIPPED";
        String modelFailureMessage = null;
        try {
            model = modelClient.generate(new SqlOptimizationModelRequest(
                "sql-optimization-1.0", "opt-" + context.execution().getId() + "-" + capture.getId(),
                "Qwen/Qwen2.5-Coder-3B-Instruct", "mysql", schemaDdl(capture.getSchemaContextJson()),
                schemaIndexes(schemaDdl(capture.getSchemaContextJson())), capture.getSqlText(), capture.getExplainJson(),
                evidenceMaps, List.of("只读 SQL；不得执行任何变更；不得自动执行索引或 SQL"),
                optimizationContext, 768));
            modelStatus = "SUCCESS_NO_CHANGE".equals(model.modelStatus()) ? "SUCCESS_NO_CHANGE" : "SUCCESS";
        } catch (BusinessException ex) {
            modelFailureMessage = ex.getMessage();
            modelStatus = isCandidateRejected(modelFailureMessage) ? "FALLBACK_VALIDATION" : "FAILED";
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
        String finding = evidence.isEmpty() ? "SQL样本已采集，未命中第一版高风险规则"
            : evidence.stream().map(OptimizationEvidence::message).collect(Collectors.joining("；"));
        Object caseName = optimizationContext.get("caseName");
        report.setOptimizationProblem(caseName instanceof String name && !name.isBlank() ? name + "：" + finding : finding);
        report.setSqlText(capture.getSqlText());
        report.setSqlFingerprint(capture.getSqlFingerprint());
        report.setExecutionPlanJson(capture.getExplainJson());
        report.setSlowSqlMetricsJson(writeJson(slowSqlMetrics(capture)));
        report.setOptimizationContent(model != null ? model.summary() + "。" + model.reasoning()
            : "FALLBACK_VALIDATION".equals(modelStatus)
                ? "Qwen 已完成推理，但候选 SQL 未通过安全或语义校验；系统保留规则诊断。原因：" + modelFailureMessage
                : "Qwen 模型服务不可用，系统已降级为规则诊断。原因：" + modelFailureMessage);
        report.setConfidence(model == null ? BigDecimal.valueOf(evidence.isEmpty() ? 45 : 72) : BigDecimal.valueOf(model.confidence() * 100));
        report.setProcessStatus("PENDING");
        report.setExecuteResult(Boolean.TRUE.equals(optimizationContext.get("demo"))
            ? "本建议基于合成 SQL、执行计划和指标生成，未经真实电网数据库实测。"
            : "本建议未在目标数据库执行，仅基于采集样本和执行计划生成。");
        report.setBeforeMetricsJson(report.getSlowSqlMetricsJson());
        report.setCaptureRecordId(capture.getId());
        report.setDiagnosisCode(evidence.isEmpty() ? "NO_RULE_HIT" : evidence.stream().map(OptimizationEvidence::diagnosisCode).collect(Collectors.joining(",")));
        if (model != null) {
            Map<String, Object> modelAction = new LinkedHashMap<>();
            modelAction.put("optimizationType", model.optimizationType());
            modelAction.put("requiredParams", model.requiredParams());
            modelAction.put("indexSuggestion", model.indexSuggestion());
            evidencePayload.put("modelAction", modelAction);
            evidenceJson = writeJson(evidencePayload);
        }
        report.setEvidenceJson(evidenceJson);
        report.setCandidateSql(model == null ? null : model.candidateSql());
        report.setIndexSuggestion(model == null ? null : model.indexSuggestion());
        report.setModelNameSnapshot(model == null ? "Qwen/Qwen2.5-Coder-3B-Instruct" : model.modelCode());
        report.setModelVersionSnapshot(model == null ? null : model.modelVersion());
        report.setModelStatus(modelStatus);
        report.setModelOutputJson(model == null ? null : model.rawOutput());
        report.setVerificationStatus("NOT_RUN");
        stateService.saveReport(report);
    }

    private boolean isCandidateRejected(String message) {
        if (message == null) return false;
        return message.contains("未返回通过校验的只读 SQL")
            || message.contains("模型返回空结果")
            || message.contains("候选SQL包含危险语句")
            || message.contains("未返回只读SQL")
            || message.contains("候选未通过业务约束校验")
            || message.contains("候选未通过安全校验")
            || message.contains("候选未通过安全或语义校验");
    }

    private Map<String, Object> readJsonMap(String raw) {
        try {
            JsonNode node = objectMapper.readTree(raw == null ? "{}" : raw);
            if (node != null && node.isObject()) {
                return objectMapper.convertValue(node, Map.class);
            }
        } catch (Exception ignored) {
            // Keep execution available; model receives an explicit empty context.
        }
        return new LinkedHashMap<>();
    }

    private List<String> schemaIndexes(String ddl) {
        List<String> indexes = new ArrayList<>();
        Matcher matcher = Pattern.compile("(?im)\\b(?:KEY|INDEX)\\s+[^,\\n\\r]+").matcher(ddl == null ? "" : ddl);
        while (matcher.find()) {
            indexes.add(matcher.group().trim());
        }
        return indexes;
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
