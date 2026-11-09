package com.xinchuang.diagnosis.ai.optimization;

import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.stereotype.Component;

@Component
@ConfigurationProperties(prefix = "ai.engine.sql-optimization")
public class SqlModelProperties {
    private String baseUrl = "http://127.0.0.1:3000";
    private Duration connectTimeout = Duration.ofSeconds(3);
    private Duration readTimeout = Duration.ofSeconds(300);
    private boolean enabled = true;
    private String modelCode = "Qwen/Qwen2.5-Coder-3B-Instruct";

    public String getBaseUrl() { return baseUrl; }
    public void setBaseUrl(String value) { baseUrl = value; }
    public Duration getConnectTimeout() { return connectTimeout; }
    public void setConnectTimeout(Duration value) { connectTimeout = value; }
    public Duration getReadTimeout() { return readTimeout; }
    public void setReadTimeout(Duration value) { readTimeout = value; }
    public boolean isEnabled() { return enabled; }
    public void setEnabled(boolean value) { enabled = value; }
    public String getModelCode() { return modelCode; }
    public void setModelCode(String value) { modelCode = value; }
}
