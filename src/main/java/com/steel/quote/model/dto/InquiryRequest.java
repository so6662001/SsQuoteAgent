package com.steel.quote.model.dto;

import com.steel.quote.model.enums.ChannelType;
import com.steel.quote.model.enums.MessageType;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import lombok.Data;

@Data
public class InquiryRequest {

    @NotNull(message = "渠道类型不能为空")
    private ChannelType channelType;

    @NotNull(message = "消息类型不能为空")
    private MessageType messageType;

    @NotBlank(message = "渠道ID不能为空")
    private String channelId;

    /** 文字内容（文字消息时必填） */
    private String textContent;

    /** 语音文件的Base64编码或URL（语音消息时必填） */
    private String voiceData;

    /** 语音格式：amr, wav, mp3 */
    private String voiceFormat;

    /** 客户ID（已知时传入） */
    private Long customerId;
}
