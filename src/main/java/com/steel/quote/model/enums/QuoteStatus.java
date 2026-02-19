package com.steel.quote.model.enums;

import lombok.Getter;

@Getter
public enum QuoteStatus {

    DRAFT("draft", "草稿"),
    SENT("sent", "已发送"),
    NEGOTIATING("negotiating", "议价中"),
    ACCEPTED("accepted", "已接受"),
    REJECTED("rejected", "已拒绝"),
    ORDERED("ordered", "已下单"),
    EXPIRED("expired", "已过期");

    private final String code;
    private final String desc;

    QuoteStatus(String code, String desc) {
        this.code = code;
        this.desc = desc;
    }
}
