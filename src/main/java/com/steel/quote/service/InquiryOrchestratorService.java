package com.steel.quote.service;

import com.steel.quote.model.dto.InquiryRequest;
import com.steel.quote.model.vo.QuoteResponseVO;

/**
 * 询价编排服务：核心业务流程编排器，协调各个子服务完成完整的询价-报价-下单流程
 */
public interface InquiryOrchestratorService {

    /**
     * 处理客户的询价消息（核心入口）
     *
     * @param request 询价请求
     * @return 机器人的应答
     */
    QuoteResponseVO handleInquiry(InquiryRequest request);
}
