package com.xinchuang.diagnosis.ai.optimization;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.xinchuang.diagnosis.common.exception.BusinessException;
import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicReference;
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

    @Test
    void sendsBentoRequestUsingTheRequiredRequestEnvelope() throws Exception {
        AtomicReference<String> requestBody = new AtomicReference<>();
        HttpServer server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/api/v1/sql/optimize", exchange -> {
            requestBody.set(new String(exchange.getRequestBody().readAllBytes(), StandardCharsets.UTF_8));
            byte[] response = ("{\"contractVersion\":\"sql-optimization-1.0\",\"requestId\":\"r-2\","
                + "\"modelCode\":\"Qwen/Qwen2.5-Coder-3B-Instruct\",\"modelVersion\":\"test\","
                + "\"summary\":\"ok\",\"optimizationType\":\"INDEX\","
                + "\"candidateSql\":\"SELECT 1\",\"indexSuggestion\":\"\",\"risk\":\"LOW\","
                + "\"reasoning\":\"test\",\"confidence\":0.8,\"validation\":{}}}")
                .getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().set("Content-Type", "application/json");
            exchange.sendResponseHeaders(200, response.length);
            exchange.getResponseBody().write(response);
            exchange.close();
        });
        server.start();
        try {
            SqlModelProperties properties = new SqlModelProperties();
            properties.setEnabled(true);
            properties.setBaseUrl("http://127.0.0.1:" + server.getAddress().getPort());
            var result = new QwenOptimizationModelClient(properties, new ObjectMapper()).generate(new SqlOptimizationModelRequest(
                "sql-optimization-1.0", "r-2", properties.getModelCode(), "mysql", "", List.of(),
                "SELECT 1", "", List.<Map<String, Object>>of(), List.of(), 128));

            assertEquals("SELECT 1", result.candidateSql());
            assertTrue(requestBody.get().contains("\"request\""));
        } finally {
            server.stop(0);
        }
    }
}
