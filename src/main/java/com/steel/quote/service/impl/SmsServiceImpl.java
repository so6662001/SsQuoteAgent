package com.steel.quote.service.impl;

import com.steel.quote.service.SmsService;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import okhttp3.*;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;

@Slf4j
@Service
@RequiredArgsConstructor
public class SmsServiceImpl implements SmsService {

    private final OkHttpClient okHttpClient;

    @Value("${steel.sms.api-url:}")
    private String smsApiUrl;

    @Value("${steel.sms.api-key:}")
    private String smsApiKey;

    @Override
    public void send(String phone, String content) {
        log.info("发送短信: phone={}, content={}", phone, content);
        // TODO: 接入实际的短信服务商 API（如阿里云短信、腾讯云短信）
    }

    @Override
    public void sendOrderNotification(String phone, String orderUrl, String orderSummary) {
        String content = String.format("【钢贸报价】您的订单已创建成功！订单详情：%s 。查看链接：%s",
                orderSummary, orderUrl);
        send(phone, content);
    }
}
