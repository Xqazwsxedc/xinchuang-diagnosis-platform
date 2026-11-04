package com.xinchuang.diagnosis.ai.optimization;

import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Component;

@Component
public class PerformanceOptimizationExecutionDispatcher {
    private final PerformanceOptimizationExecutionOrchestrator orchestrator;

    public PerformanceOptimizationExecutionDispatcher(PerformanceOptimizationExecutionOrchestrator orchestrator) { this.orchestrator = orchestrator; }

    @Async("performanceOptimizationExecutor")
    public void submit(Long executionId) { orchestrator.execute(executionId); }
}
