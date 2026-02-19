package com.steel.quote.service;

import com.steel.quote.model.dto.ParsedInquiryItem;
import com.steel.quote.model.entity.Inventory;

import java.util.List;

/**
 * 库存匹配服务：根据解析出的询价信息，匹配库存中的商品
 */
public interface InventoryMatchService {

    /**
     * 精确匹配库存
     */
    List<Inventory> exactMatch(ParsedInquiryItem item);

    /**
     * 模糊匹配：查找相似或替代商品
     */
    List<Inventory> fuzzyMatch(ParsedInquiryItem item);

    /**
     * 综合匹配：先精确匹配，不足时补充模糊匹配
     */
    List<Inventory> match(ParsedInquiryItem item);
}
