package com.xinchuang.diagnosis.system.service;

import com.xinchuang.diagnosis.common.exception.BusinessException;
import com.xinchuang.diagnosis.security.LoginUser;
import com.xinchuang.diagnosis.security.UserContext;
import com.xinchuang.diagnosis.system.dto.AnnouncementContent;
import com.xinchuang.diagnosis.system.mapper.AnnouncementMapper;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class AnnouncementService {
    private static final AnnouncementContent DEFAULT = new AnnouncementContent(
        "故障预测准确率达到60%、预测准确率提升至少15%以上",
        "故障修复时间平均在2小时内、修复效率提升至少30%以上"
    );

    private final AnnouncementMapper mapper;
    private final AuditLogService auditLogService;

    public AnnouncementService(AnnouncementMapper mapper, AuditLogService auditLogService) {
        this.mapper = mapper;
        this.auditLogService = auditLogService;
    }

    public AnnouncementContent current() {
        AnnouncementContent content = mapper.findCurrent();
        return content == null ? DEFAULT : content;
    }

    @Transactional
    public AnnouncementContent publish(AnnouncementContent request) {
        LoginUser user = UserContext.get();
        if (user == null || !user.getRoles().contains("admin")) {
            throw new BusinessException(403, "仅系统管理员可以发布公告");
        }
        AnnouncementContent content = new AnnouncementContent(
            request.firstMessage().strip(),
            request.secondMessage() == null ? "" : request.secondMessage().strip()
        );
        mapper.publish(content);
        auditLogService.recordSuccess("系统公告", "PUBLISH", "SYSTEM_ANNOUNCEMENT", 1L, "发布系统公告");
        return content;
    }
}
