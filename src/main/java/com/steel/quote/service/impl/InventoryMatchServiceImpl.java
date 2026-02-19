package com.steel.quote.service.impl;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.steel.quote.model.dto.ParsedInquiryItem;
import com.steel.quote.model.entity.Inventory;
import com.steel.quote.repository.InventoryMapper;
import com.steel.quote.service.InventoryMatchService;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.apache.commons.lang3.StringUtils;
import org.springframework.stereotype.Service;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;

@Slf4j
@Service
@RequiredArgsConstructor
public class InventoryMatchServiceImpl implements InventoryMatchService {

    private final InventoryMapper inventoryMapper;

    @Override
    public List<Inventory> exactMatch(ParsedInquiryItem item) {
        LambdaQueryWrapper<Inventory> query = new LambdaQueryWrapper<>();
        query.like(StringUtils.isNotBlank(item.getCategory()), Inventory::getCategoryName, item.getCategory());
        query.like(StringUtils.isNotBlank(item.getSpec()), Inventory::getSpec, item.getSpec());
        query.eq(StringUtils.isNotBlank(item.getMaterial()), Inventory::getMaterial, item.getMaterial());
        query.eq(StringUtils.isNotBlank(item.getOrigin()), Inventory::getOrigin, item.getOrigin());
        query.gt(Inventory::getStockQuantity, BigDecimal.ZERO);
        query.orderByAsc(Inventory::getGuidePrice);
        query.last("LIMIT 10");

        return inventoryMapper.selectList(query);
    }

    @Override
    public List<Inventory> fuzzyMatch(ParsedInquiryItem item) {
        LambdaQueryWrapper<Inventory> query = new LambdaQueryWrapper<>();
        query.like(StringUtils.isNotBlank(item.getCategory()), Inventory::getCategoryName, item.getCategory());
        query.like(StringUtils.isNotBlank(item.getSpec()), Inventory::getSpec, item.getSpec());
        query.gt(Inventory::getStockQuantity, BigDecimal.ZERO);
        query.orderByAsc(Inventory::getGuidePrice);
        query.last("LIMIT 20");

        return inventoryMapper.selectList(query);
    }

    @Override
    public List<Inventory> match(ParsedInquiryItem item) {
        List<Inventory> exactResults = exactMatch(item);
        if (!exactResults.isEmpty()) {
            return exactResults;
        }

        log.info("精确匹配无结果，尝试模糊匹配: category={}, spec={}", item.getCategory(), item.getSpec());
        List<Inventory> fuzzyResults = fuzzyMatch(item);
        if (!fuzzyResults.isEmpty()) {
            return fuzzyResults;
        }

        LambdaQueryWrapper<Inventory> broadQuery = new LambdaQueryWrapper<>();
        broadQuery.like(StringUtils.isNotBlank(item.getCategory()), Inventory::getCategoryName, item.getCategory());
        broadQuery.gt(Inventory::getStockQuantity, BigDecimal.ZERO);
        broadQuery.orderByAsc(Inventory::getGuidePrice);
        broadQuery.last("LIMIT 10");

        return inventoryMapper.selectList(broadQuery);
    }
}
