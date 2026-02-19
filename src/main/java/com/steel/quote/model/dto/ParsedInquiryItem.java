package com.steel.quote.model.dto;

import lombok.Data;

import java.math.BigDecimal;
import java.util.List;

@Data
public class ParsedInquiryItem {

    private String category;

    private String spec;

    private String material;

    private String origin;

    /** 负差要求 */
    private BigDecimal tolerance;

    /** 单重要求 */
    private BigDecimal unitWeight;

    /** 数量（吨）或件数 */
    private BigDecimal quantity;

    /** 该条目缺少的必填字段名称列表 */
    private List<String> missingFields;

    /** 原始描述文本 */
    private String rawText;

    /** 信息是否完整 */
    public boolean isComplete() {
        return missingFields == null || missingFields.isEmpty();
    }
}
