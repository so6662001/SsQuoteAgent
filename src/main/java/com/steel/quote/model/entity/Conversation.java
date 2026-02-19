package com.steel.quote.model.entity;

import com.baomidou.mybatisplus.annotation.*;
import com.steel.quote.model.enums.ChannelType;
import com.steel.quote.model.enums.ConversationState;
import lombok.Data;

import java.time.LocalDateTime;

@Data
@TableName("t_conversation")
public class Conversation {

    @TableId(type = IdType.ASSIGN_ID)
    private Long id;

    private Long customerId;

    @EnumValue
    private ChannelType channelType;

    /** 会话通道标识：企业微信userId 或 H5 sessionId */
    private String channelId;

    @EnumValue
    private ConversationState state;

    /** 会话上下文 JSON，存储多轮对话的累积信息 */
    private String contextJson;

    /** 关联的报价单ID */
    private Long quoteId;

    private LocalDateTime lastActiveTime;

    @TableField(fill = FieldFill.INSERT)
    private LocalDateTime createTime;

    @TableField(fill = FieldFill.INSERT_UPDATE)
    private LocalDateTime updateTime;

    @TableLogic
    private Integer deleted;
}
