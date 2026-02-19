package com.steel.quote.model.dto;

import lombok.Data;

import java.util.List;

@Data
public class NlpParseResult {

    /** 用户意图：inquiry(询价), supplement(补充信息), negotiate(议价), confirm(确认), cancel(取消) */
    private String intent;

    /** 解析出的询价条目列表 */
    private List<ParsedInquiryItem> items;

    /** 议价时的目标价格 */
    private String negotiatePrice;

    /** 引用的条目索引（议价/补充时） */
    private Integer referenceItemIndex;

    /** 补充的字段和值 */
    private String supplementField;
    private String supplementValue;

    /** 原始文本 */
    private String rawText;

    /** 解析置信度 0-1 */
    private Double confidence;
}
