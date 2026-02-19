package com.steel.quote.model.vo;

import lombok.Data;

import java.time.LocalDateTime;

@Data
public class ChatMessageVO {

    private String role;

    private String content;

    private String messageType;

    private LocalDateTime createTime;

    /** 附带的报价信息 */
    private QuoteResponseVO quoteResponse;
}
