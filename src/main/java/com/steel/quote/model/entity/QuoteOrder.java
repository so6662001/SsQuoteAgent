package com.steel.quote.model.entity;

import com.baomidou.mybatisplus.annotation.*;
import com.steel.quote.model.enums.ChannelType;
import com.steel.quote.model.enums.QuoteStatus;
import lombok.Data;

import java.math.BigDecimal;
import java.time.LocalDateTime;

@Data
@TableName("t_quote_order")
public class QuoteOrder {

    @TableId(type = IdType.ASSIGN_ID)
    private Long id;

    private Long conversationId;

    private Long customerId;

    @EnumValue
    private ChannelType channelType;

    @EnumValue
    private QuoteStatus status;

    /** 报价总金额 */
    private BigDecimal totalAmount;

    /** 报价总重量（吨） */
    private BigDecimal totalWeight;

    /** 当前选中的方案编号(1/2/3) */
    private Integer selectedPlan;

    /** 外部订单系统的订单ID */
    private String externalOrderId;

    /** 外部订单链接 */
    private String externalOrderUrl;

    private LocalDateTime expireTime;

    @TableField(fill = FieldFill.INSERT)
    private LocalDateTime createTime;

    @TableField(fill = FieldFill.INSERT_UPDATE)
    private LocalDateTime updateTime;

    @TableLogic
    private Integer deleted;
}
