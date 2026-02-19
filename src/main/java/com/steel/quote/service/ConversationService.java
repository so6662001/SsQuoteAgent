package com.steel.quote.service;

import com.steel.quote.model.dto.ConversationContext;
import com.steel.quote.model.enums.ChannelType;

/**
 * 会话管理服务：管理多轮对话的状态
 */
public interface ConversationService {

    /**
     * 获取或创建会话上下文
     */
    ConversationContext getOrCreateContext(String channelId, ChannelType channelType, Long customerId);

    /**
     * 保存会话上下文到 Redis
     */
    void saveContext(ConversationContext context);

    /**
     * 获取会话上下文
     */
    ConversationContext getContext(String channelId);

    /**
     * 关闭会话
     */
    void closeContext(String channelId);
}
