package com.steel.quote.service.impl;

import com.steel.quote.model.dto.ConversationContext;
import com.steel.quote.model.dto.ParsedInquiryItem;
import com.steel.quote.model.dto.PricingPlan;
import com.steel.quote.model.entity.Customer;
import com.steel.quote.model.entity.Inventory;
import com.steel.quote.model.enums.CustomerType;
import com.steel.quote.service.InventoryMatchService;
import com.steel.quote.service.PricingStrategyService;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

@Slf4j
@Service
@RequiredArgsConstructor
public class PricingStrategyServiceImpl implements PricingStrategyService {

    private final InventoryMatchService inventoryMatchService;

    /** 利润客户加价率 */
    private static final BigDecimal PROFIT_MARKUP = new BigDecimal("0.05");
    /** 价格敏感客户加价率 */
    private static final BigDecimal SENSITIVE_MARKUP = new BigDecimal("0.02");
    /** 新客户加价率 */
    private static final BigDecimal NEW_MARKUP = new BigDecimal("0.035");
    /** VIP客户加价率 */
    private static final BigDecimal VIP_MARKUP = new BigDecimal("0.015");
    /** 大单折扣阈值（吨） */
    private static final BigDecimal BULK_THRESHOLD = new BigDecimal("50");
    /** 大单折扣率 */
    private static final BigDecimal BULK_DISCOUNT = new BigDecimal("0.01");

    @Override
    public List<PricingPlan> generatePlans(ConversationContext context, Customer customer) {
        List<PricingPlan> plans = new ArrayList<>();

        PricingPlan plan1 = generatePrimaryPlan(context, customer);
        if (plan1 != null) plans.add(plan1);

        PricingPlan plan2 = generateAlternativePlan(context, customer);
        if (plan2 != null) plans.add(plan2);

        PricingPlan plan3 = generateRecommendedPlan(context, customer);
        if (plan3 != null) plans.add(plan3);

        return plans;
    }

    private PricingPlan generatePrimaryPlan(ConversationContext context, Customer customer) {
        PricingPlan plan = new PricingPlan();
        plan.setPlanNo(1);
        plan.setPlanName("精确匹配方案");
        plan.setDescription("根据您的需求精确匹配的最优报价");

        List<PricingPlan.PricingPlanItem> planItems = new ArrayList<>();
        BigDecimal totalAmount = BigDecimal.ZERO;
        BigDecimal totalWeight = BigDecimal.ZERO;

        for (ParsedInquiryItem inquiryItem : context.getPendingItems()) {
            List<Inventory> matches = inventoryMatchService.exactMatch(inquiryItem);
            if (matches.isEmpty()) {
                matches = inventoryMatchService.match(inquiryItem);
            }
            if (matches.isEmpty()) continue;

            Inventory bestMatch = selectBestInventory(matches, inquiryItem, customer);
            BigDecimal quotePrice = calculateQuotePrice(bestMatch, customer, inquiryItem.getQuantity());

            PricingPlan.PricingPlanItem planItem = buildPlanItem(bestMatch, quotePrice, inquiryItem.getQuantity());
            planItem.setRecommendation("最佳匹配");
            planItems.add(planItem);

            totalAmount = totalAmount.add(planItem.getSubtotal());
            totalWeight = totalWeight.add(inquiryItem.getQuantity());
        }

        if (planItems.isEmpty()) return null;

        plan.setItems(planItems);
        plan.setTotalAmount(totalAmount);
        plan.setTotalWeight(totalWeight);
        return plan;
    }

    private PricingPlan generateAlternativePlan(ConversationContext context, Customer customer) {
        PricingPlan plan = new PricingPlan();
        plan.setPlanNo(2);
        plan.setPlanName("经济替代方案");
        plan.setDescription("价格更优的替代产品方案");

        List<PricingPlan.PricingPlanItem> planItems = new ArrayList<>();
        BigDecimal totalAmount = BigDecimal.ZERO;
        BigDecimal totalWeight = BigDecimal.ZERO;

        for (ParsedInquiryItem inquiryItem : context.getPendingItems()) {
            List<Inventory> matches = inventoryMatchService.fuzzyMatch(inquiryItem);
            if (matches.isEmpty()) continue;

            Inventory cheapest = matches.stream()
                    .min(Comparator.comparing(Inventory::getGuidePrice))
                    .orElse(null);
            if (cheapest == null) continue;

            BigDecimal quotePrice = calculateQuotePrice(cheapest, customer, inquiryItem.getQuantity());
            PricingPlan.PricingPlanItem planItem = buildPlanItem(cheapest, quotePrice, inquiryItem.getQuantity());
            planItem.setRecommendation("价格最优");
            planItems.add(planItem);

            totalAmount = totalAmount.add(planItem.getSubtotal());
            totalWeight = totalWeight.add(inquiryItem.getQuantity());
        }

        if (planItems.isEmpty()) return null;

        plan.setItems(planItems);
        plan.setTotalAmount(totalAmount);
        plan.setTotalWeight(totalWeight);
        return plan;
    }

    private PricingPlan generateRecommendedPlan(ConversationContext context, Customer customer) {
        PricingPlan plan = new PricingPlan();
        plan.setPlanNo(3);
        plan.setPlanName("库存充足推荐方案");
        plan.setDescription("库存充足、交期有保障的推荐方案");

        List<PricingPlan.PricingPlanItem> planItems = new ArrayList<>();
        BigDecimal totalAmount = BigDecimal.ZERO;
        BigDecimal totalWeight = BigDecimal.ZERO;

        for (ParsedInquiryItem inquiryItem : context.getPendingItems()) {
            List<Inventory> matches = inventoryMatchService.match(inquiryItem);
            if (matches.isEmpty()) continue;

            Inventory stockRich = matches.stream()
                    .max(Comparator.comparing(Inventory::getStockQuantity))
                    .orElse(null);
            if (stockRich == null) continue;

            BigDecimal quotePrice = calculateQuotePrice(stockRich, customer, inquiryItem.getQuantity());
            PricingPlan.PricingPlanItem planItem = buildPlanItem(stockRich, quotePrice, inquiryItem.getQuantity());
            planItem.setRecommendation("库存充足，发货快");
            planItems.add(planItem);

            totalAmount = totalAmount.add(planItem.getSubtotal());
            totalWeight = totalWeight.add(inquiryItem.getQuantity());
        }

        if (planItems.isEmpty()) return null;

        plan.setItems(planItems);
        plan.setTotalAmount(totalAmount);
        plan.setTotalWeight(totalWeight);
        return plan;
    }

    private Inventory selectBestInventory(List<Inventory> candidates, ParsedInquiryItem item, Customer customer) {
        return candidates.stream()
                .filter(inv -> inv.getStockQuantity().compareTo(
                        item.getQuantity() != null ? item.getQuantity() : BigDecimal.ONE) >= 0)
                .min(Comparator.comparing(Inventory::getGuidePrice))
                .orElse(candidates.get(0));
    }

    private BigDecimal calculateQuotePrice(Inventory inventory, Customer customer, BigDecimal quantity) {
        BigDecimal basePrice = inventory.getGuidePrice();
        BigDecimal markupRate = getMarkupRate(customer);
        BigDecimal price = basePrice.multiply(BigDecimal.ONE.add(markupRate));

        if (quantity != null && quantity.compareTo(BULK_THRESHOLD) > 0) {
            price = price.multiply(BigDecimal.ONE.subtract(BULK_DISCOUNT));
        }

        BigDecimal floorPrice = inventory.getFloorPrice();
        if (floorPrice != null && price.compareTo(floorPrice) < 0) {
            price = floorPrice;
        }

        return price.setScale(0, RoundingMode.HALF_UP);
    }

    private BigDecimal getMarkupRate(Customer customer) {
        if (customer == null || customer.getCustomerType() == null) {
            return NEW_MARKUP;
        }
        return switch (customer.getCustomerType()) {
            case PROFIT -> PROFIT_MARKUP;
            case PRICE_SENSITIVE -> SENSITIVE_MARKUP;
            case VIP -> VIP_MARKUP;
            case NEW -> NEW_MARKUP;
        };
    }

    @Override
    public PricingPlan negotiate(PricingPlan currentPlan, Customer customer,
                                 BigDecimal targetPrice, int itemIndex, int negotiationRound) {
        PricingPlan adjustedPlan = new PricingPlan();
        adjustedPlan.setPlanNo(currentPlan.getPlanNo());
        adjustedPlan.setPlanName(currentPlan.getPlanName() + "(议价后)");
        adjustedPlan.setDescription("议价第" + negotiationRound + "轮调整");

        List<PricingPlan.PricingPlanItem> adjustedItems = new ArrayList<>();
        BigDecimal totalAmount = BigDecimal.ZERO;
        BigDecimal totalWeight = BigDecimal.ZERO;

        BigDecimal maxDiscountRate = getMaxDiscountRate(customer, negotiationRound);

        for (int i = 0; i < currentPlan.getItems().size(); i++) {
            PricingPlan.PricingPlanItem item = currentPlan.getItems().get(i);
            PricingPlan.PricingPlanItem adjusted = new PricingPlan.PricingPlanItem();
            adjusted.setInventoryId(item.getInventoryId());
            adjusted.setCategoryName(item.getCategoryName());
            adjusted.setSpec(item.getSpec());
            adjusted.setMaterial(item.getMaterial());
            adjusted.setOrigin(item.getOrigin());
            adjusted.setTolerance(item.getTolerance());
            adjusted.setUnitWeight(item.getUnitWeight());
            adjusted.setStockQuantity(item.getStockQuantity());
            adjusted.setQuantity(item.getQuantity());

            if (itemIndex == -1 || itemIndex == i) {
                BigDecimal currentPrice = item.getQuotePrice();
                BigDecimal minPrice = currentPrice.multiply(BigDecimal.ONE.subtract(maxDiscountRate));
                BigDecimal newPrice;

                if (targetPrice != null && targetPrice.compareTo(minPrice) >= 0) {
                    newPrice = targetPrice;
                } else {
                    newPrice = minPrice.setScale(0, RoundingMode.HALF_UP);
                }

                adjusted.setQuotePrice(newPrice);
            } else {
                adjusted.setQuotePrice(item.getQuotePrice());
            }

            adjusted.setSubtotal(adjusted.getQuotePrice().multiply(adjusted.getQuantity()));
            adjustedItems.add(adjusted);

            totalAmount = totalAmount.add(adjusted.getSubtotal());
            totalWeight = totalWeight.add(adjusted.getQuantity());
        }

        adjustedPlan.setItems(adjustedItems);
        adjustedPlan.setTotalAmount(totalAmount);
        adjustedPlan.setTotalWeight(totalWeight);

        return adjustedPlan;
    }

    private BigDecimal getMaxDiscountRate(Customer customer, int round) {
        BigDecimal baseDiscount = new BigDecimal("0.02");
        if (customer != null && customer.getCustomerType() == CustomerType.VIP) {
            baseDiscount = new BigDecimal("0.03");
        }
        BigDecimal roundFactor = BigDecimal.valueOf(round).multiply(new BigDecimal("0.005"));
        return baseDiscount.add(roundFactor).min(new BigDecimal("0.05"));
    }

    private PricingPlan.PricingPlanItem buildPlanItem(Inventory inv, BigDecimal quotePrice, BigDecimal quantity) {
        PricingPlan.PricingPlanItem item = new PricingPlan.PricingPlanItem();
        item.setInventoryId(inv.getId());
        item.setCategoryName(inv.getCategoryName());
        item.setSpec(inv.getSpec());
        item.setMaterial(inv.getMaterial());
        item.setOrigin(inv.getOrigin());
        item.setTolerance(inv.getTolerance());
        item.setUnitWeight(inv.getUnitWeight());
        item.setStockQuantity(inv.getStockQuantity());
        item.setQuotePrice(quotePrice);
        item.setQuantity(quantity != null ? quantity : BigDecimal.ONE);
        item.setSubtotal(item.getQuotePrice().multiply(item.getQuantity()));
        return item;
    }
}
