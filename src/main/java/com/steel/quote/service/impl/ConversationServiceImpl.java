package com.steel.quote.service.impl;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.steel.quote.model.dto.ConversationContext;
import com.steel.quote.model.entity.Conversation;
import com.steel.quote.model.enums.ChannelType;
import com.steel.quote.model.enums.ConversationState;
import com.steel.quote.repository.ConversationMapper;
import com.steel.quote.service.ConversationService;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.data.redis.core.RedisTemplate;
import org.springframework.stereotype.Service;

import java.time.LocalDateTime;
import java.util.concurrent.TimeUnit;

@Slf4j
@Service
@RequiredArgsConstructor
public class ConversationServiceImpl implements ConversationService {

    private static final String CONTEXT_KEY_PREFIX = "steel:conversation:ctx:";
    private static final long CONTEXT_TTL_HOURS = 24;

    private final RedisTemplate<String, Object> redisTemplate;
    private final ConversationMapper conversationMapper;
    private final ObjectMapper objectMapper;

    @Override
    public ConversationContext getOrCreateContext(String channelId, ChannelType channelType, Long customerId) {
        ConversationContext context = getContext(channelId);
        if (context != null) {
            context.setLastActiveTime(LocalDateTime.now());
            return context;
        }

        Conversation conversation = new Conversation();
        conversation.setChannelId(channelId);
        conversation.setChannelType(channelType);
        conversation.setCustomerId(customerId);
        conversation.setState(ConversationState.IDLE);
        conversation.setLastActiveTime(LocalDateTime.now());
        conversationMapper.insert(conversation);

        context = new ConversationContext();
        context.setConversationId(conversation.getId());
        context.setCustomerId(customerId);
        context.setState(ConversationState.IDLE);
        context.setLastActiveTime(LocalDateTime.now());

        saveContext(context, channelId);
        return context;
    }

    @Override
    public void saveContext(ConversationContext context) {
        log.warn("saveContext called without channelId, context will not be persisted to Redis");
    }

    public void saveContext(ConversationContext context, String channelId) {
        try {
            String key = CONTEXT_KEY_PREFIX + channelId;
            String json = objectMapper.writeValueAsString(context);
            redisTemplate.opsForValue().set(key, json, CONTEXT_TTL_HOURS, TimeUnit.HOURS);

            Conversation conversation = new Conversation();
            conversation.setId(context.getConversationId());
            conversation.setState(context.getState());
            conversation.setContextJson(json);
            conversation.setLastActiveTime(LocalDateTime.now());
            conversationMapper.updateById(conversation);
        } catch (Exception e) {
            log.error("保存会话上下文失败: channelId={}", channelId, e);
        }
    }

    @Override
    public ConversationContext getContext(String channelId) {
        try {
            String key = CONTEXT_KEY_PREFIX + channelId;
            Object value = redisTemplate.opsForValue().get(key);
            if (value == null) return null;
            String json = value instanceof String ? (String) value : objectMapper.writeValueAsString(value);
            return objectMapper.readValue(json, ConversationContext.class);
        } catch (Exception e) {
            log.error("获取会话上下文失败: channelId={}", channelId, e);
            return null;
        }
    }

    @Override
    public void closeContext(String channelId) {
        String key = CONTEXT_KEY_PREFIX + channelId;
        redisTemplate.delete(key);
    }
}
