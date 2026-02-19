package com.steel.quote.model.entity;

import com.baomidou.mybatisplus.annotation.*;
import lombok.Data;

import java.math.BigDecimal;
import java.time.LocalDateTime;

@Data
@TableName("t_inventory")
public class Inventory {

    @TableId(type = IdType.ASSIGN_ID)
    private Long id;

    private Long categoryId;

    private String categoryName;

    /** 规格，如 HRB400 Φ12 */
    private String spec;

    private String material;

    private String origin;

    /** 负差（mm） */
    private BigDecimal tolerance;

    /** 理论单重（kg/m） */
    private BigDecimal unitWeight;

    /** 库存数量（吨） */
    private BigDecimal stockQuantity;

    /** 采购成本价（元/吨） */
    private BigDecimal costPrice;

    /** 销售指导价（元/吨） */
    private BigDecimal guidePrice;

    /** 最低售价（元/吨） */
    private BigDecimal floorPrice;

    /** 仓库 */
    private String warehouse;

    /** 批号 */
    private String batchNo;

    @TableField(fill = FieldFill.INSERT)
    private LocalDateTime createTime;

    @TableField(fill = FieldFill.INSERT_UPDATE)
    private LocalDateTime updateTime;

    @TableLogic
    private Integer deleted;
}
