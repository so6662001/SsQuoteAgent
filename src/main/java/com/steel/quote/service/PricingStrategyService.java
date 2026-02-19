package com.steel.quote.service;

import com.steel.quote.model.dto.ConversationContext;
import com.steel.quote.model.dto.PricingPlan;
import com.steel.quote.model.entity.Customer;

import java.math.BigDecimal;
import java.util.List;

/**
 * 定价策略服务：根据客户类型、采购量、库存情况生成最优报价方案
 */
public interface PricingStrategyService {

    /**
     * 生成3种报价方案
     *
     * @param context  会话上下文，包含客户的询价条目
     * @param customer 客户信息
     * @return 3种报价方案列表
     */
    List<PricingPlan> generatePlans(ConversationContext context, Customer customer);

    /**
     * 处理议价请求
     *
     * @param currentPlan     当前方案
     * @param customer        客户
     * @param targetPrice     客户期望价格（元/吨）
     * @param itemIndex       针对第几个商品议价（-1 表示整单）
     * @param negotiationRound 第几轮议价
     * @return 调整后的方案，null 表示无法接受
     */
    PricingPlan negotiate(PricingPlan currentPlan, Customer customer,
                          BigDecimal targetPrice, int itemIndex, int negotiationRound);
}
