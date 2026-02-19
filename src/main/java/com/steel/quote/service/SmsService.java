package com.steel.quote.service;

/**
 * 短信服务：发送订单通知短信
 */
public interface SmsService {

    /**
     * 发送短信
     *
     * @param phone   手机号
     * @param content 短信内容
     */
    void send(String phone, String content);

    /**
     * 发送订单链接短信
     */
    void sendOrderNotification(String phone, String orderUrl, String orderSummary);
}
