package com.steel.quote.model.dto;

import lombok.Data;

import java.math.BigDecimal;
import java.util.List;

@Data
public class PricingPlan {

    /** 方案编号：1=精确匹配首选, 2=替代方案, 3=推荐方案 */
    private Integer planNo;

    private String planName;

    private String description;

    private List<PricingPlanItem> items;

    private BigDecimal totalAmount;

    private BigDecimal totalWeight;

    @Data
    public static class PricingPlanItem {

        private Long inventoryId;

        private String categoryName;

        private String spec;

        private String material;

        private String origin;

        private BigDecimal tolerance;

        private BigDecimal unitWeight;

        /** 库存余量 */
        private BigDecimal stockQuantity;

        /** 报价单价 */
        private BigDecimal quotePrice;

        /** 数量 */
        private BigDecimal quantity;

        /** 小计 */
        private BigDecimal subtotal;

        /** 推荐理由 */
        private String recommendation;
    }
}
