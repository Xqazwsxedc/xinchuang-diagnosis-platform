package com.xinchuang.diagnosis.system.mapper;

import com.xinchuang.diagnosis.system.dto.AnnouncementContent;
import org.apache.ibatis.annotations.Insert;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

@Mapper
public interface AnnouncementMapper {
    @Select("SELECT first_message, second_message FROM system_announcement WHERE id = 1")
    AnnouncementContent findCurrent();

    @Insert("""
        INSERT INTO system_announcement (id, first_message, second_message)
        VALUES (1, #{content.firstMessage}, #{content.secondMessage})
        ON DUPLICATE KEY UPDATE first_message = #{content.firstMessage}, second_message = #{content.secondMessage}
        """)
    void publish(@Param("content") AnnouncementContent content);
}
