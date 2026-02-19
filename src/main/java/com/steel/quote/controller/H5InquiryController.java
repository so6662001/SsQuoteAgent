package com.steel.quote.controller;

import com.steel.quote.model.dto.InquiryRequest;
import com.steel.quote.model.vo.QuoteResponseVO;
import com.steel.quote.model.vo.R;
import com.steel.quote.service.InquiryOrchestratorService;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.web.bind.annotation.*;

@Slf4j
@RestController
@RequestMapping("/api/h5")
@RequiredArgsConstructor
public class H5InquiryController {

    private final InquiryOrchestratorService inquiryOrchestratorService;

    /**
     * H5页面通过 REST API 发送询价消息（用于不支持 WebSocket 的降级场景）
     */
    @PostMapping("/inquiry")
    public R<QuoteResponseVO> inquiry(@Valid @RequestBody InquiryRequest request) {
        QuoteResponseVO response = inquiryOrchestratorService.handleInquiry(request);
        return R.ok(response);
    }

    /**
     * 获取会话历史（用于H5页面刷新后恢复对话）
     */
    @GetMapping("/conversation/{channelId}")
    public R<String> getConversation(@PathVariable String channelId) {
        // TODO: 从数据库获取历史消息
        return R.ok("会话历史");
    }
}
