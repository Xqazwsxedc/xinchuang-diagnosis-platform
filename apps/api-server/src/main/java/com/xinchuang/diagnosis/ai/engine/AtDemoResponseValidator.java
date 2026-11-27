package com.xinchuang.diagnosis.ai.engine;

import com.xinchuang.diagnosis.common.exception.BusinessException;
import java.util.HashSet;
import java.util.Set;
import org.springframework.util.StringUtils;

/** Keep the saved curve, threshold and anomaly positions consistent. */
final class AtDemoResponseValidator {
    private AtDemoResponseValidator() { }

    static void validate(TimeSeriesInferenceRequest request, TimeSeriesInferenceResponse response) {
        if (response == null || response.getScores() == null
                || response.getScores().size() != AtDemoConstants.SAMPLE_COUNT
                || request.getTimestamps().size() != AtDemoConstants.SAMPLE_COUNT
                || response.getScoreThreshold() == null || !Double.isFinite(response.getScoreThreshold())
                || !StringUtils.hasText(response.getModelVersion()) || response.getModelVersion().length() > 100
                || response.getScores().stream().anyMatch(score -> score == null || !Double.isFinite(score))
                || response.getAnomalies() == null) {
            throw new BusinessException(503, "AT模型分数响应不完整");
        }
        Set<Integer> actual = new HashSet<>();
        for (TimeSeriesInferenceResponse.AnomalyPoint point : response.getAnomalies()) {
            if (point == null || point.getIndex() == null || point.getIndex() < 0
                    || point.getIndex() >= AtDemoConstants.SAMPLE_COUNT || !actual.add(point.getIndex())
                    || !"combined".equals(point.getMetricCode())
                    || !request.getTimestamps().get(point.getIndex()).equals(point.getTimestamp())
                    || point.getScore() == null
                    || Double.compare(point.getScore(), response.getScores().get(point.getIndex())) != 0
                    || point.getValue() == null || !Double.isFinite(point.getValue())) {
                throw new BusinessException(503, "AT模型异常点位置、时间或分数不一致");
            }
        }
        for (int index = 0; index < response.getScores().size(); index++) {
            if (actual.contains(index) != (response.getScores().get(index) >= response.getScoreThreshold())) {
                throw new BusinessException(503, "AT模型异常点与检测阈值不一致");
            }
        }
    }
}
