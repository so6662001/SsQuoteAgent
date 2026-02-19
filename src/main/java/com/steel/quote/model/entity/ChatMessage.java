package com.steel.quote.model.entity;

import com.baomidou.mybatisplus.annotation.*;
import com.steel.quote.model.enums.MessageType;
import lombok.Data;

import java.time.LocalDateTime;

@Data
@TableName("t_chat_message")
public class ChatMessage {

    @TableId(type = IdType.ASSIGN_ID)
    private Long id;

    private Long conversationId;

    /** bot / customer */
    private String role;

    @EnumValue
    private MessageType messageType;

    /** 文字内容（语音转文字后也存这里） */
    private String content;

    /** 原始语音文件URL */
    private String voiceUrl;

    @TableField(fill = FieldFill.INSERT)
    private LocalDateTime createTime;
}
