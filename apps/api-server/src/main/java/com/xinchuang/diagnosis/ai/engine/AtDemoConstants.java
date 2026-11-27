package com.xinchuang.diagnosis.ai.engine;

public final class AtDemoConstants {
    public static final String MODEL_CODE = "anomaly-transformer-smd";
    public static final String METRIC_CODE = "AT_38D";
    public static final long RESOURCE_ID = 1900000000000009001L;
    public static final int SAMPLE_COUNT = 1000;
    public static final int FEATURE_COUNT = 38;
    public static final int EXECUTION_TIMEOUT_MINUTES = 10;
    public static final String TIMEOUT_MESSAGE = "AT检测执行超时（10分钟），请手动重新执行";

    private AtDemoConstants() { }
}
