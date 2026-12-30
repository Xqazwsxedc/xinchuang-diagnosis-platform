package com.xinchuang.diagnosis.system.controller;

import com.xinchuang.diagnosis.common.api.ApiResponse;
import com.xinchuang.diagnosis.system.dto.AnnouncementContent;
import com.xinchuang.diagnosis.system.service.AnnouncementService;
import jakarta.validation.Valid;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/system/announcement")
public class AnnouncementController {
    private final AnnouncementService service;

    public AnnouncementController(AnnouncementService service) {
        this.service = service;
    }

    @GetMapping
    public ApiResponse<AnnouncementContent> current() {
        return ApiResponse.ok(service.current());
    }

    @PutMapping
    public ApiResponse<AnnouncementContent> publish(@Valid @RequestBody AnnouncementContent request) {
        return ApiResponse.ok(service.publish(request));
    }
}
