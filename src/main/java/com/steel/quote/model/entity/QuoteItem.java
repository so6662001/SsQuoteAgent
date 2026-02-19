package com.steel.quote.model.entity;

import com.baomidou.mybatisplus.annotation.*;
import lombok.Data;

import java.math.BigDecimal;
import java.time.LocalDateTime;

@Data
@TableName("t_quote_item")
public class QuoteItem {

    @TableId(type = IdType.ASSIGN_ID)
    private Long id;

    private Long quoteOrderId;

    /** 方案编号：1=首选，2=替代方案，3=推荐方案 */
    private Integer planNo;

    private Long inventoryId;

    private Long categoryId;

    private String categoryName;

    private String spec;

    private String material;

    private String origin;

    private BigDecimal tolerance;

    private BigDecimal unitWeight;

    /** 报价单价（元/吨） */
    private BigDecimal quotePrice;

    /** 协商后的最终价格 */
    private BigDecimal finalPrice;

    /** 数量（吨） */
    private BigDecimal quantity;

    /** 小计金额 */
    private BigDecimal subtotal;

    /** 推荐理由 */
    private String recommendation;

    @TableField(fill = FieldFill.INSERT)
    private LocalDateTime createTime;

    @TableField(fill = FieldFill.INSERT_UPDATE)
    private LocalDateTime updateTime;

    @TableLogic
    private Integer deleted;
}
