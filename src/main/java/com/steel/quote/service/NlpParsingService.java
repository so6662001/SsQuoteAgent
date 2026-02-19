package com.steel.quote.service;

import com.steel.quote.model.dto.ConversationContext;
import com.steel.quote.model.dto.NlpParseResult;

/**
 * NLP 解析服务：利用大模型解析客户的自然语言询价，提取结构化信息
 */
public interface NlpParsingService {

    /**
     * 解析客户消息，返回结构化结果
     *
     * @param text    客户发送的文字内容
     * @param context 当前会话上下文，用于多轮对话理解
     * @return 解析结果
     */
    NlpParseResult parse(String text, ConversationContext context);
}
