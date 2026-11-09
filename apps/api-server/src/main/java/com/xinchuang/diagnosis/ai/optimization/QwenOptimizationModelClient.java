package com.xinchuang.diagnosis.ai.optimization;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.xinchuang.diagnosis.common.exception.BusinessException;
import java.util.List;
import java.util.Map;
import java.util.regex.Pattern;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.util.StringUtils;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;

@Component
public class QwenOptimizationModelClient implements OptimizationModelClient {
    private static final Pattern WRITE_KEYWORD = Pattern.compile("\\b(ALTER|DROP|UPDATE|DELETE|INSERT|CREATE|TRUNCATE|GRANT|REVOKE|MERGE|CALL)\\b", Pattern.CASE_INSENSITIVE);
    private final RestClient client;
    private final ObjectMapper objectMapper;
    private final SqlModelProperties properties;

    public QwenOptimizationModelClient(SqlModelProperties properties, ObjectMapper objectMapper) {
        this.properties = properties;
        this.objectMapper = objectMapper;
        SimpleClientHttpRequestFactory factory = new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(properties.getConnectTimeout());
        factory.setReadTimeout(properties.getReadTimeout());
        this.client = RestClient.builder().baseUrl(properties.getBaseUrl()).requestFactory(factory).build();
    }

    @Override
    public SqlOptimizationModelResponse generate(SqlOptimizationModelRequest request) {
        if (!properties.isEnabled()) throw new BusinessException(503, "Qwen SQL 优化模型未启用");
        try {
            JsonNode response = client.post().uri("/api/v1/sql/optimize")
                .body(Map.of("request", request))
                .retrieve().body(JsonNode.class);
            if (response == null) throw new BusinessException(503, "Qwen模型返回为空");
            if (response.has("errorCode")) {
                String detail = response.path("error").asText(response.path("errorCode").asText());
                throw new BusinessException(503, "Qwen模型调用失败：" + detail);
            }
            if (!request.requestId().equals(response.path("requestId").asText())) throw new BusinessException(503, "Qwen响应与请求ID不一致");
            if (!"sql-optimization-1.0".equals(response.path("contractVersion").asText())) throw new BusinessException(503, "Qwen响应契约版本不匹配");
            String candidate = response.path("candidateSql").asText("").trim();
            validateCandidate(candidate);
            return new SqlOptimizationModelResponse(
                response.path("contractVersion").asText(), response.path("requestId").asText(), response.path("modelCode").asText(),
                response.path("modelVersion").asText(), response.path("summary").asText(), response.path("optimizationType").asText(),
                candidate, response.path("indexSuggestion").asText(""), response.path("risk").asText("MEDIUM"),
                response.path("reasoning").asText(""), response.path("confidence").asDouble(0), objectMapper.convertValue(response.path("validation"), Map.class),
                response.path("requiredParams").isArray() ? objectMapper.convertValue(response.path("requiredParams"), List.class) : List.of(),
                response.path("modelStatus").asText("SUCCESS"), response.toString());
        } catch (BusinessException ex) {
            throw ex;
        } catch (RestClientException ex) {
            throw new BusinessException(503, "Qwen模型服务不可用");
        } catch (Exception ex) {
            throw new BusinessException(503, "Qwen模型响应格式不合法");
        }
    }

    private void validateCandidate(String candidate) {
        if (!StringUtils.hasText(candidate) || !candidate.matches("(?is)^(SELECT|WITH)\\b.*")) throw new BusinessException(503, "Qwen未返回只读SQL");
        if (WRITE_KEYWORD.matcher(candidate).find() || candidate.indexOf(';') != candidate.lastIndexOf(';')) throw new BusinessException(503, "Qwen候选SQL包含危险语句");
    }
}
