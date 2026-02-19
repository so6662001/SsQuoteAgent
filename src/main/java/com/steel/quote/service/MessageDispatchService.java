package com.steel.quote.service;

import com.steel.quote.model.enums.ChannelType;
import com.steel.quote.model.vo.QuoteResponseVO;

/**
 * 消息分发服务：根据渠道将消息发送给客户
 */
public interface MessageDispatchService {

    /**
     * 发送文字消息给客户
     */
    void sendTextMessage(String channelId, ChannelType channelType, String message);

    /**
     * 发送报价单给客户
     */
    void sendQuoteResponse(String channelId, ChannelType channelType, QuoteResponseVO response);

    /**
     * 发送订单链接给客户（企业微信或短信）
     */
    void sendOrderLink(String channelId, ChannelType channelType, String orderUrl, String phone);
}
