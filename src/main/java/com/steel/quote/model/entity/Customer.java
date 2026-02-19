package com.steel.quote.model.entity;

import com.baomidou.mybatisplus.annotation.*;
import com.steel.quote.model.enums.CustomerType;
import lombok.Data;

import java.math.BigDecimal;
import java.time.LocalDateTime;

@Data
@TableName("t_customer")
public class Customer {

    @TableId(type = IdType.ASSIGN_ID)
    private Long id;

    private String name;

    private String phone;

    private String wechatWorkUserId;

    private String companyName;

    @EnumValue
    private CustomerType customerType;

    /** 历史成交均价偏离率，用于判断价格敏感度 */
    private BigDecimal priceDeviationRate;

    /** 历史累计采购量（吨） */
    private BigDecimal totalPurchaseVolume;

    /** 历史成交次数 */
    private Integer dealCount;

    @TableField(fill = FieldFill.INSERT)
    private LocalDateTime createTime;

    @TableField(fill = FieldFill.INSERT_UPDATE)
    private LocalDateTime updateTime;

    @TableLogic
    private Integer deleted;
}
