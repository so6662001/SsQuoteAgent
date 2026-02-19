package com.steel.quote.service.impl;

import com.steel.quote.handler.H5WebSocketHandler;
import com.steel.quote.model.dto.PricingPlan;
import com.steel.quote.model.enums.ChannelType;
import com.steel.quote.model.vo.QuoteResponseVO;
import com.steel.quote.service.MessageDispatchService;
import com.steel.quote.service.SmsService;
import com.steel.quote.service.WeChatWorkService;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;

import java.math.BigDecimal;
import java.util.List;

@Slf4j
@Service
@RequiredArgsConstructor
public class MessageDispatchServiceImpl implements MessageDispatchService {

    private final WeChatWorkService weChatWorkService;
    private final H5WebSocketHandler h5WebSocketHandler;
    private final SmsService smsService;

    @Override
    @Async("inquiryExecutor")
    public void sendTextMessage(String channelId, ChannelType channelType, String message) {
        switch (channelType) {
            case WECHAT_WORK -> weChatWorkService.sendTextMessage(channelId, message);
            case H5 -> h5WebSocketHandler.sendMessage(channelId, message);
        }
    }

    @Override
    @Async("inquiryExecutor")
    public void sendQuoteResponse(String channelId, ChannelType channelType, QuoteResponseVO response) {
        if (response.getBotMessage() != null) {
            sendTextMessage(channelId, channelType, response.getBotMessage());
        }

        if (response.isQuoteReady() && response.getPlans() != null) {
            String quoteMarkdown = buildQuoteMarkdown(response.getPlans());
            switch (channelType) {
                case WECHAT_WORK -> weChatWorkService.sendMarkdownMessage(channelId, quoteMarkdown);
                case H5 -> h5WebSocketHandler.sendMessage(channelId, quoteMarkdown);
            }
        }
    }

    @Override
    @Async("inquiryExecutor")
    public void sendOrderLink(String channelId, ChannelType channelType, String orderUrl, String phone) {
        String message = "订单已创建成功！\n订单链接：" + orderUrl;
        sendTextMessage(channelId, channelType, message);

        if (phone != null && !phone.isBlank()) {
            smsService.sendOrderNotification(phone, orderUrl, "钢材订单");
        }
    }

    private String buildQuoteMarkdown(List<PricingPlan> plans) {
        StringBuilder sb = new StringBuilder();
        sb.append("## 📋 报价单\n\n");

        for (PricingPlan plan : plans) {
            sb.append("### 方案").append(plan.getPlanNo()).append("：").append(plan.getPlanName()).append("\n");
            sb.append("> ").append(plan.getDescription()).append("\n\n");

            sb.append("| 品名 | 规格 | 材质 | 产地 | 单价(元/吨) | 数量(吨) | 小计(元) |\n");
            sb.append("|------|------|------|------|------------|---------|--------|\n");

            for (PricingPlan.PricingPlanItem item : plan.getItems()) {
                sb.append(String.format("| %s | %s | %s | %s | %s | %s | %s |\n",
                        item.getCategoryName(),
                        item.getSpec() != null ? item.getSpec() : "-",
                        item.getMaterial() != null ? item.getMaterial() : "-",
                        item.getOrigin() != null ? item.getOrigin() : "-",
                        item.getQuotePrice().toPlainString(),
                        item.getQuantity().toPlainString(),
                        item.getSubtotal().toPlainString()));
            }

            sb.append(String.format("\n**合计：%s 吨，总价 %s 元**\n\n",
                    plan.getTotalWeight().toPlainString(),
                    plan.getTotalAmount().toPlainString()));
        }

        sb.append("---\n");
        sb.append("💬 回复 **方案1/2/3** 选择方案\n");
        sb.append("💰 可直接回复期望价格进行议价\n");
        sb.append("✅ 回复 **确认下单** 直接下单\n");

        return sb.toString();
    }
}
