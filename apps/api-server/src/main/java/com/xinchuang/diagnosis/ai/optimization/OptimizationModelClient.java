package com.xinchuang.diagnosis.ai.optimization;

import com.xinchuang.diagnosis.common.exception.BusinessException;

public interface OptimizationModelClient {
    SqlOptimizationModelResponse generate(SqlOptimizationModelRequest request) throws BusinessException;
}
