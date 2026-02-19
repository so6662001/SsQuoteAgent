package com.steel.quote.model.enums;

import lombok.Getter;

@Getter
public enum MessageType {

    TEXT("text", "文字消息"),
    VOICE("voice", "语音消息");

    private final String code;
    private final String desc;

    MessageType(String code, String desc) {
        this.code = code;
        this.desc = desc;
    }
}
