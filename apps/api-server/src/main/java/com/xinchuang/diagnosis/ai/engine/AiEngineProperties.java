package com.xinchuang.diagnosis.ai.engine;

import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.stereotype.Component;

@Component
@ConfigurationProperties(prefix = "ai.engine.bentoml")
public class AiEngineProperties {
    private String baseUrl = "http://127.0.0.1:3000";
    private Duration connectTimeout = Duration.ofSeconds(3);
    private Duration readTimeout = Duration.ofSeconds(30);
    private String atBaseUrl = "http://127.0.0.1:3001";
    private Duration atReadTimeout = Duration.ofSeconds(120);

    public String getBaseUrl() { return baseUrl; }
    public void setBaseUrl(String baseUrl) { this.baseUrl = baseUrl; }
    public Duration getConnectTimeout() { return connectTimeout; }
    public void setConnectTimeout(Duration connectTimeout) { this.connectTimeout = connectTimeout; }
    public Duration getReadTimeout() { return readTimeout; }
    public void setReadTimeout(Duration readTimeout) { this.readTimeout = readTimeout; }
    public String getAtBaseUrl() { return atBaseUrl; }
    public void setAtBaseUrl(String atBaseUrl) { this.atBaseUrl = atBaseUrl; }
    public Duration getAtReadTimeout() { return atReadTimeout; }
    public void setAtReadTimeout(Duration atReadTimeout) { this.atReadTimeout = atReadTimeout; }
}
