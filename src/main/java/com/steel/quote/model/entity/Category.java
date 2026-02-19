package com.steel.quote.model.entity;

import com.baomidou.mybatisplus.annotation.*;
import lombok.Data;

import java.time.LocalDateTime;

@Data
@TableName("t_category")
public class Category {

    @TableId(type = IdType.ASSIGN_ID)
    private Long id;

    private String name;

    private String code;

    /** 是否需要材质字段 */
    private Boolean requireMaterial;

    /** 是否需要产地字段 */
    private Boolean requireOrigin;

    /** 是否需要负差字段 */
    private Boolean requireTolerance;

    /** 是否需要单重字段 */
    private Boolean requireUnitWeight;

    /** 是否需要规格字段 */
    private Boolean requireSpec;

    /** 品类别名列表，逗号分隔，辅助 NLP 识别 */
    private String aliases;

    private Integer sortOrder;

    @TableField(fill = FieldFill.INSERT)
    private LocalDateTime createTime;

    @TableField(fill = FieldFill.INSERT_UPDATE)
    private LocalDateTime updateTime;

    @TableLogic
    private Integer deleted;
}
