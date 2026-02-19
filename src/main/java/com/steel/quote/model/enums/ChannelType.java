package com.steel.quote.model.enums;

import lombok.Getter;

@Getter
public enum ChannelType {

    WECHAT_WORK("wechat_work", "企业微信"),
    H5("h5", "H5页面");

    private final String code;
    private final String desc;

    ChannelType(String code, String desc) {
        this.code = code;
        this.desc = desc;
    }
}
