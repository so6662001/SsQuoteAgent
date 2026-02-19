package com.steel.quote.model.enums;

import lombok.Getter;

@Getter
public enum ConversationState {

    IDLE("idle", "空闲"),
    COLLECTING_INFO("collecting_info", "收集询价信息"),
    CONFIRMING_ITEMS("confirming_items", "确认询价条目"),
    QUOTING("quoting", "报价中"),
    NEGOTIATING("negotiating", "议价中"),
    PENDING_ORDER("pending_order", "待下单确认"),
    ORDER_PLACED("order_placed", "已下单"),
    CLOSED("closed", "已关闭");

    private final String code;
    private final String desc;

    ConversationState(String code, String desc) {
        this.code = code;
        this.desc = desc;
    }
}
