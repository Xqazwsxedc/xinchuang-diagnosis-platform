package com.xinchuang.diagnosis.ai.engine;

import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertThrows;

import com.xinchuang.diagnosis.common.exception.BusinessException;
import java.util.ArrayList;
import java.util.List;
import java.util.stream.IntStream;
import org.junit.jupiter.api.Test;

class AtDemoResponseValidatorTest {
    static TimeSeriesInferenceRequest request() {
        var request = new TimeSeriesInferenceRequest();
        request.setModelCode(AtDemoConstants.MODEL_CODE);
        request.setTimestamps(IntStream.range(0, 1000).mapToObj(i -> 1000L + i * 60L).toList());
        return request;
    }

    static TimeSeriesInferenceResponse response() {
        var response = new TimeSeriesInferenceResponse();
        response.setModelVersion("anomaly-transformer-smd-1.0.0");
        response.setScores(new ArrayList<>(java.util.Collections.nCopies(1000, 0.0000001)));
        response.setScoreThreshold(0.0000005);
        response.getScores().set(999, 0.0000007);
        var point = new TimeSeriesInferenceResponse.AnomalyPoint();
        point.setMetricCode("combined"); point.setIndex(999); point.setTimestamp(request().getTimestamps().get(999));
        point.setScore(0.0000007); point.setValue(0.5);
        response.setAnomalies(new ArrayList<>(List.of(point)));
        return response;
    }

    @Test void acceptsPreciseScoresAndAlsoAnEmptyAnomalySet() {
        var response = response();
        assertDoesNotThrow(() -> AtDemoResponseValidator.validate(request(), response));
        response.setScoreThreshold(1.0); response.setAnomalies(List.of());
        assertDoesNotThrow(() -> AtDemoResponseValidator.validate(request(), response));
    }

    @Test void rejectsMissingNonFiniteOrUnversionedScores() {
        var shortResponse = response(); shortResponse.getScores().remove(0);
        var nan = response(); nan.getScores().set(5, Double.NaN);
        var infinite = response(); infinite.setScoreThreshold(Double.POSITIVE_INFINITY);
        var unversioned = response(); unversioned.setModelVersion(" ");
        for (var invalid : List.of(shortResponse, nan, infinite, unversioned)) {
            assertThrows(BusinessException.class, () -> AtDemoResponseValidator.validate(request(), invalid));
        }
    }

    @Test void rejectsDuplicateOutOfRangeAndMismatchedAnomalies() {
        var duplicate = response(); duplicate.getAnomalies().add(duplicate.getAnomalies().get(0));
        var outside = response(); outside.getAnomalies().get(0).setIndex(1000);
        var wrongTime = response(); wrongTime.getAnomalies().get(0).setTimestamp(1L);
        var wrongScore = response(); wrongScore.getAnomalies().get(0).setScore(1.0);
        var missing = response(); missing.setAnomalies(List.of());
        var below = response(); below.setScoreThreshold(1.0);
        for (var invalid : List.of(duplicate, outside, wrongTime, wrongScore, missing, below)) {
            assertThrows(BusinessException.class, () -> AtDemoResponseValidator.validate(request(), invalid));
        }
    }
}
