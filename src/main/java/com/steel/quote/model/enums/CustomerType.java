package com.steel.quote.model.enums;

import lombok.Getter;

@Getter
public enum CustomerType {

    PROFIT("profit", "利润客户"),
    PRICE_SENSITIVE("price_sensitive", "价格敏感客户"),
    NEW("new", "新客户"),
    VIP("vip", "VIP客户");

    private final String code;
    private final String desc;

    CustomerType(String code, String desc) {
        this.code = code;
        this.desc = desc;
    }
}
