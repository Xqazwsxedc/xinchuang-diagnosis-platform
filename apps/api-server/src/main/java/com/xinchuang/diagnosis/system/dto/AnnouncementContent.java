package com.xinchuang.diagnosis.system.dto;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record AnnouncementContent(
    @NotBlank(message = "请输入第一段公告")
    @Size(max = 160, message = "每段公告最多 160 字")
    String firstMessage,

    @Size(max = 160, message = "每段公告最多 160 字")
    String secondMessage
) {
}
