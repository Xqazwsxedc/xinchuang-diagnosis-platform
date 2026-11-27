package com.xinchuang.diagnosis.ai.engine;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.*;

import com.xinchuang.diagnosis.ai.entity.AiTask;
import com.xinchuang.diagnosis.ai.entity.TaskExecRecord;
import com.xinchuang.diagnosis.common.exception.BusinessException;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.jdbc.core.JdbcTemplate;

class AtDemoFaultPredictionInputProviderTest {
    private final JdbcTemplate jdbc = mock(JdbcTemplate.class);
    private final AtDemoFaultPredictionInputProvider provider = new AtDemoFaultPredictionInputProvider(jdbc);

    private AiTask task() {
        var task = new AiTask(); task.setTargetType("DB_RESOURCE");
        task.setTargetId(AtDemoConstants.RESOURCE_ID); task.setMetricCodes(AtDemoConstants.METRIC_CODE);
        return task;
    }
    private TaskExecRecord execution() {
        var record = new TaskExecRecord(); record.setId(12L);
        record.setInputStartTime(LocalDateTime.now().minusMinutes(999));
        record.setInputEndTime(record.getInputStartTime().plusMinutes(999));
        return record;
    }
    private List<Map<String, Object>> rows() {
        var rows = new ArrayList<Map<String, Object>>();
        for (int i = 0; i < 1000; i++) {
            var row = new LinkedHashMap<String, Object>(); row.put("sample_index", i);
            for (int f = 1; f <= 38; f++) row.put(String.format("f%02d", f), 0.25);
            rows.add(row);
        }
        return rows;
    }
    @Test void readsOnlyFeaturesFromTheRenamedSchemaInOrder() {
        when(jdbc.queryForList(anyString())).thenReturn(rows());
        var request = provider.load(task(), execution()).request();
        assertEquals(38, request.getFeatures().size()); assertEquals(1000, request.getTimestamps().size());
        assertFalse(request.getFeatures().containsKey("original_label"));
        var sql = ArgumentCaptor.forClass(String.class); verify(jdbc).queryForList(sql.capture());
        assertTrue(sql.getValue().contains("`分布式数据库`.`at_timeseries_sample` ORDER BY sample_index"));
        assertFalse(sql.getValue().contains("original_label"));
    }
    @Test void rejectsIncompleteNonContiguousAndInvalidFeatures() {
        var missing = rows(); missing.remove(999);
        var gap = rows(); gap.get(8).put("sample_index", 9);
        var nan = rows(); nan.get(8).put("f38", Double.NaN);
        var absent = rows(); absent.get(8).remove("f38");
        for (var invalid : List.of(missing, gap, nan, absent)) {
            when(jdbc.queryForList(anyString())).thenReturn(invalid);
            assertThrows(BusinessException.class, () -> provider.load(task(), execution()));
        }
    }
    @Test void rejectsAnUnrelatedResourceBeforeReadingSamples() {
        var wrong = task(); wrong.setTargetId(1L);
        assertThrows(BusinessException.class, () -> provider.load(wrong, execution()));
        verifyNoInteractions(jdbc);
    }
}
