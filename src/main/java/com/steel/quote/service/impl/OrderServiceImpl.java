package com.steel.quote.service.impl;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.steel.quote.model.dto.PricingPlan;
import com.steel.quote.model.entity.Customer;
import com.steel.quote.model.entity.QuoteItem;
import com.steel.quote.model.entity.QuoteOrder;
import com.steel.quote.model.enums.QuoteStatus;
import com.steel.quote.repository.QuoteItemMapper;
import com.steel.quote.repository.QuoteOrderMapper;
import com.steel.quote.service.OrderService;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import okhttp3.*;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;

import java.time.LocalDateTime;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

@Slf4j
@Service
@RequiredArgsConstructor
public class OrderServiceImpl implements OrderService {

    private final QuoteOrderMapper quoteOrderMapper;
    private final QuoteItemMapper quoteItemMapper;
    private final OkHttpClient okHttpClient;
    private final ObjectMapper objectMapper;

    @Value("${steel.external-order.api-url:http://localhost:8081/api/orders}")
    private String externalOrderApiUrl;

    @Value("${steel.external-order.api-key:}")
    private String externalOrderApiKey;

    @Override
    public QuoteOrder createQuoteOrder(Long conversationId, Customer customer, PricingPlan plan) {
        QuoteOrder order = new QuoteOrder();
        order.setConversationId(conversationId);
        order.setCustomerId(customer.getId());
        order.setStatus(QuoteStatus.DRAFT);
        order.setTotalAmount(plan.getTotalAmount());
        order.setTotalWeight(plan.getTotalWeight());
        order.setSelectedPlan(plan.getPlanNo());
        order.setExpireTime(LocalDateTime.now().plusHours(24));
        quoteOrderMapper.insert(order);

        for (PricingPlan.PricingPlanItem planItem : plan.getItems()) {
            QuoteItem item = new QuoteItem();
            item.setQuoteOrderId(order.getId());
            item.setPlanNo(plan.getPlanNo());
            item.setInventoryId(planItem.getInventoryId());
            item.setCategoryName(planItem.getCategoryName());
            item.setSpec(planItem.getSpec());
            item.setMaterial(planItem.getMaterial());
            item.setOrigin(planItem.getOrigin());
            item.setTolerance(planItem.getTolerance());
            item.setUnitWeight(planItem.getUnitWeight());
            item.setQuotePrice(planItem.getQuotePrice());
            item.setQuantity(planItem.getQuantity());
            item.setSubtotal(planItem.getSubtotal());
            item.setRecommendation(planItem.getRecommendation());
            quoteItemMapper.insert(item);
        }

        return order;
    }

    @Override
    public String placeExternalOrder(QuoteOrder quoteOrder) {
        try {
            List<QuoteItem> items = quoteItemMapper.selectByQuoteOrderId(quoteOrder.getId());

            Map<String, Object> orderPayload = new HashMap<>();
            orderPayload.put("sourceOrderId", quoteOrder.getId().toString());
            orderPayload.put("customerId", quoteOrder.getCustomerId().toString());
            orderPayload.put("totalAmount", quoteOrder.getTotalAmount());
            orderPayload.put("totalWeight", quoteOrder.getTotalWeight());
            orderPayload.put("items", items.stream().map(item -> {
                Map<String, Object> m = new HashMap<>();
                m.put("categoryName", item.getCategoryName());
                m.put("spec", item.getSpec());
                m.put("material", item.getMaterial());
                m.put("origin", item.getOrigin());
                m.put("price", item.getFinalPrice() != null ? item.getFinalPrice() : item.getQuotePrice());
                m.put("quantity", item.getQuantity());
                m.put("subtotal", item.getSubtotal());
                return m;
            }).toList());

            String json = objectMapper.writeValueAsString(orderPayload);
            Request request = new Request.Builder()
                    .url(externalOrderApiUrl)
                    .post(RequestBody.create(json, MediaType.parse("application/json")))
                    .addHeader("Authorization", "Bearer " + externalOrderApiKey)
                    .addHeader("Content-Type", "application/json")
                    .build();

            try (Response response = okHttpClient.newCall(request).execute()) {
                String body = response.body() != null ? response.body().string() : "";
                if (response.isSuccessful()) {
                    JsonNode root = objectMapper.readTree(body);
                    String externalOrderId = root.path("orderId").asText();
                    String orderUrl = root.path("orderUrl").asText();

                    quoteOrder.setExternalOrderId(externalOrderId);
                    quoteOrder.setExternalOrderUrl(orderUrl);
                    quoteOrder.setStatus(QuoteStatus.ORDERED);
                    quoteOrderMapper.updateById(quoteOrder);

                    return orderUrl;
                } else {
                    log.error("外部下单失败: status={}, body={}", response.code(), body);
                    return null;
                }
            }
        } catch (Exception e) {
            log.error("外部下单异常: orderId={}", quoteOrder.getId(), e);
            return null;
        }
    }

    @Override
    public void updateQuoteStatus(Long quoteOrderId, String status) {
        QuoteOrder order = quoteOrderMapper.selectById(quoteOrderId);
        if (order != null) {
            order.setStatus(QuoteStatus.valueOf(status.toUpperCase()));
            quoteOrderMapper.updateById(order);
        }
    }
}
