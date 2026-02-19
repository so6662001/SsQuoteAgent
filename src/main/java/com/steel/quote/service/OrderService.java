package com.steel.quote.service;

import com.steel.quote.model.dto.PricingPlan;
import com.steel.quote.model.entity.Customer;
import com.steel.quote.model.entity.QuoteOrder;

/**
 * 订单服务：处理下单、调用外部订单系统
 */
public interface OrderService {

    /**
     * 根据选中的报价方案创建内部订单
     */
    QuoteOrder createQuoteOrder(Long conversationId, Customer customer, PricingPlan plan);

    /**
     * 调用外部订单系统API下单
     *
     * @return 外部订单系统返回的订单URL
     */
    String placeExternalOrder(QuoteOrder quoteOrder);

    /**
     * 更新报价单状态
     */
    void updateQuoteStatus(Long quoteOrderId, String status);
}
