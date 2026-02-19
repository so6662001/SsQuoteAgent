package com.steel.quote.service.impl;

import com.steel.quote.model.dto.*;
import com.steel.quote.model.entity.Customer;
import com.steel.quote.model.entity.QuoteOrder;
import com.steel.quote.model.enums.ChannelType;
import com.steel.quote.model.enums.ConversationState;
import com.steel.quote.model.enums.MessageType;
import com.steel.quote.model.vo.QuoteResponseVO;
import com.steel.quote.repository.CustomerMapper;
import com.steel.quote.service.*;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;

import java.math.BigDecimal;
import java.util.List;
import java.util.stream.Collectors;

@Slf4j
@Service
@RequiredArgsConstructor
public class InquiryOrchestratorServiceImpl implements InquiryOrchestratorService {

    private final VoiceRecognitionService voiceRecognitionService;
    private final NlpParsingService nlpParsingService;
    private final ConversationService conversationService;
    private final ConversationServiceImpl conversationServiceImpl;
    private final InventoryMatchService inventoryMatchService;
    private final PricingStrategyService pricingStrategyService;
    private final OrderService orderService;
    private final MessageDispatchService messageDispatchService;
    private final CustomerMapper customerMapper;

    @Override
    public QuoteResponseVO handleInquiry(InquiryRequest request) {
        String textContent = extractText(request);

        ConversationContext context = conversationService.getOrCreateContext(
                request.getChannelId(), request.getChannelType(), request.getCustomerId());

        Customer customer = request.getCustomerId() != null
                ? customerMapper.selectById(request.getCustomerId()) : null;

        NlpParseResult parseResult = nlpParsingService.parse(textContent, context);

        QuoteResponseVO response = switch (parseResult.getIntent()) {
            case "inquiry" -> handleNewInquiry(context, parseResult, customer, request);
            case "supplement" -> handleSupplement(context, parseResult, customer, request);
            case "negotiate" -> handleNegotiate(context, parseResult, customer, request);
            case "confirm" -> handleConfirm(context, customer, request);
            case "cancel" -> handleCancel(context, request);
            default -> handleNewInquiry(context, parseResult, customer, request);
        };

        conversationServiceImpl.saveContext(context, request.getChannelId());
        return response;
    }

    private String extractText(InquiryRequest request) {
        if (request.getMessageType() == MessageType.VOICE) {
            return voiceRecognitionService.recognize(request.getVoiceData(), request.getVoiceFormat());
        }
        return request.getTextContent();
    }

    /**
     * 处理新询价
     */
    private QuoteResponseVO handleNewInquiry(ConversationContext context, NlpParseResult parseResult,
                                              Customer customer, InquiryRequest request) {
        context.mergeItems(parseResult.getItems());
        context.setState(ConversationState.COLLECTING_INFO);

        List<ParsedInquiryItem> incompleteItems = context.getPendingItems().stream()
                .filter(item -> !item.isComplete())
                .toList();

        QuoteResponseVO response = new QuoteResponseVO();

        if (!incompleteItems.isEmpty()) {
            String prompt = buildMissingInfoPrompt(incompleteItems);
            response.setNeedMoreInfo(true);
            response.setMissingInfoPrompt(prompt);
            response.setBotMessage(prompt);
            response.setQuoteReady(false);
        } else {
            return generateQuote(context, customer, request);
        }

        return response;
    }

    /**
     * 处理信息补充
     */
    private QuoteResponseVO handleSupplement(ConversationContext context, NlpParseResult parseResult,
                                              Customer customer, InquiryRequest request) {
        if (parseResult.getReferenceItemIndex() != null && parseResult.getSupplementField() != null) {
            int idx = parseResult.getReferenceItemIndex();
            if (idx >= 0 && idx < context.getPendingItems().size()) {
                ParsedInquiryItem item = context.getPendingItems().get(idx);
                applySupplementField(item, parseResult.getSupplementField(), parseResult.getSupplementValue());
            }
        }

        if (parseResult.getItems() != null && !parseResult.getItems().isEmpty()) {
            for (ParsedInquiryItem newItem : parseResult.getItems()) {
                for (ParsedInquiryItem pending : context.getPendingItems()) {
                    if (pending.getCategory() != null && pending.getCategory().equals(newItem.getCategory())) {
                        if (newItem.getSpec() != null) pending.setSpec(newItem.getSpec());
                        if (newItem.getMaterial() != null) pending.setMaterial(newItem.getMaterial());
                        if (newItem.getOrigin() != null) pending.setOrigin(newItem.getOrigin());
                        if (newItem.getTolerance() != null) pending.setTolerance(newItem.getTolerance());
                        if (newItem.getUnitWeight() != null) pending.setUnitWeight(newItem.getUnitWeight());
                        if (newItem.getQuantity() != null) pending.setQuantity(newItem.getQuantity());
                    }
                }
            }
        }

        List<ParsedInquiryItem> stillIncomplete = context.getPendingItems().stream()
                .filter(item -> !item.isComplete())
                .toList();

        if (!stillIncomplete.isEmpty()) {
            QuoteResponseVO response = new QuoteResponseVO();
            String prompt = buildMissingInfoPrompt(stillIncomplete);
            response.setNeedMoreInfo(true);
            response.setMissingInfoPrompt(prompt);
            response.setBotMessage(prompt);
            return response;
        }

        return generateQuote(context, customer, request);
    }

    /**
     * 处理议价
     */
    private QuoteResponseVO handleNegotiate(ConversationContext context, NlpParseResult parseResult,
                                             Customer customer, InquiryRequest request) {
        QuoteResponseVO response = new QuoteResponseVO();

        if (context.getPricingPlans() == null || context.getPricingPlans().isEmpty()) {
            response.setBotMessage("您还没有收到报价，请先告诉我需要什么商品。");
            return response;
        }

        if (!context.canNegotiate()) {
            response.setBotMessage("议价次数已达上限，当前报价已是最优价格。如需下单请回复'确认下单'。");
            return response;
        }

        context.setNegotiationRound(context.getNegotiationRound() + 1);
        context.setState(ConversationState.NEGOTIATING);

        BigDecimal targetPrice = null;
        try {
            if (parseResult.getNegotiatePrice() != null) {
                targetPrice = new BigDecimal(parseResult.getNegotiatePrice());
            }
        } catch (NumberFormatException e) {
            log.warn("议价金额格式无效: {}", parseResult.getNegotiatePrice());
        }

        int selectedPlanIndex = 0;
        PricingPlan currentPlan = context.getPricingPlans().get(selectedPlanIndex);
        int itemIndex = parseResult.getReferenceItemIndex() != null ? parseResult.getReferenceItemIndex() : -1;

        PricingPlan adjustedPlan = pricingStrategyService.negotiate(
                currentPlan, customer, targetPrice, itemIndex, context.getNegotiationRound());

        context.getPricingPlans().set(selectedPlanIndex, adjustedPlan);

        response.setPlans(context.getPricingPlans());
        response.setQuoteReady(true);
        response.setBotMessage(String.format("已为您调整价格（第%d轮议价），请查看更新后的报价：",
                context.getNegotiationRound()));
        response.setQuoteOrderId(context.getQuoteOrderId());

        return response;
    }

    /**
     * 处理确认下单
     */
    private QuoteResponseVO handleConfirm(ConversationContext context, Customer customer, InquiryRequest request) {
        QuoteResponseVO response = new QuoteResponseVO();

        if (context.getPricingPlans() == null || context.getPricingPlans().isEmpty()) {
            response.setBotMessage("暂无可确认的报价方案，请先询价。");
            return response;
        }

        context.setState(ConversationState.PENDING_ORDER);
        PricingPlan selectedPlan = context.getPricingPlans().get(0);

        QuoteOrder order = orderService.createQuoteOrder(context.getConversationId(), customer, selectedPlan);
        String orderUrl = orderService.placeExternalOrder(order);

        if (orderUrl != null) {
            context.setState(ConversationState.ORDER_PLACED);
            response.setOrderCreated(true);
            response.setOrderUrl(orderUrl);
            response.setBotMessage("订单已成功创建！感谢您的信任。");

            String phone = customer != null ? customer.getPhone() : null;
            messageDispatchService.sendOrderLink(request.getChannelId(), request.getChannelType(), orderUrl, phone);
        } else {
            response.setBotMessage("订单创建中，请稍候...");
            response.setOrderCreated(false);
        }

        return response;
    }

    /**
     * 处理取消
     */
    private QuoteResponseVO handleCancel(ConversationContext context, InquiryRequest request) {
        context.setState(ConversationState.CLOSED);
        conversationService.closeContext(request.getChannelId());

        QuoteResponseVO response = new QuoteResponseVO();
        response.setBotMessage("已取消当前询价。如需重新询价，随时联系我！");
        return response;
    }

    /**
     * 生成报价
     */
    private QuoteResponseVO generateQuote(ConversationContext context, Customer customer, InquiryRequest request) {
        context.setState(ConversationState.QUOTING);

        List<PricingPlan> plans = pricingStrategyService.generatePlans(context, customer);
        context.setPricingPlans(plans);

        QuoteResponseVO response = new QuoteResponseVO();

        if (plans.isEmpty()) {
            response.setBotMessage("抱歉，当前没有找到匹配的库存。我们会尽快为您安排货源，请稍后再来询价。");
            response.setQuoteReady(false);
        } else {
            QuoteOrder order = orderService.createQuoteOrder(context.getConversationId(), customer, plans.get(0));
            context.setQuoteOrderId(order.getId());

            response.setQuoteOrderId(order.getId());
            response.setPlans(plans);
            response.setQuoteReady(true);
            response.setBotMessage("为您找到以下报价方案，共" + plans.size() + "种方案供您选择：");
        }

        return response;
    }

    private String buildMissingInfoPrompt(List<ParsedInquiryItem> incompleteItems) {
        StringBuilder sb = new StringBuilder("还需要您补充以下信息：\n");
        for (int i = 0; i < incompleteItems.size(); i++) {
            ParsedInquiryItem item = incompleteItems.get(i);
            sb.append(String.format("%d. %s", i + 1, item.getCategory() != null ? item.getCategory() : "商品"));
            if (item.getSpec() != null) sb.append(" ").append(item.getSpec());
            sb.append(" - 缺少：");
            sb.append(item.getMissingFields().stream()
                    .map(this::fieldToChineseName)
                    .collect(Collectors.joining("、")));
            sb.append("\n");
        }
        sb.append("\n请补充以上信息，我会为您查找最优报价。");
        return sb.toString();
    }

    private String fieldToChineseName(String field) {
        return switch (field) {
            case "category" -> "品类";
            case "spec" -> "规格";
            case "material" -> "材质";
            case "origin" -> "产地";
            case "tolerance" -> "负差要求";
            case "unitWeight" -> "单重要求";
            case "quantity" -> "数量/重量";
            default -> field;
        };
    }

    private void applySupplementField(ParsedInquiryItem item, String field, String value) {
        switch (field) {
            case "spec" -> item.setSpec(value);
            case "material" -> item.setMaterial(value);
            case "origin" -> item.setOrigin(value);
            case "tolerance" -> item.setTolerance(new BigDecimal(value));
            case "unitWeight" -> item.setUnitWeight(new BigDecimal(value));
            case "quantity" -> item.setQuantity(new BigDecimal(value));
        }
    }
}
