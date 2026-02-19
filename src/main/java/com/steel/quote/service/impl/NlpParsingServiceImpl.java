package com.steel.quote.service.impl;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.steel.quote.config.AiServiceProperties;
import com.steel.quote.config.CategoryFieldConfig;
import com.steel.quote.model.dto.ConversationContext;
import com.steel.quote.model.dto.NlpParseResult;
import com.steel.quote.model.dto.ParsedInquiryItem;
import com.steel.quote.service.NlpParsingService;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import okhttp3.*;
import org.springframework.stereotype.Service;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;

@Slf4j
@Service
@RequiredArgsConstructor
public class NlpParsingServiceImpl implements NlpParsingService {

    private final OkHttpClient okHttpClient;
    private final AiServiceProperties aiProperties;
    private final CategoryFieldConfig categoryFieldConfig;
    private final ObjectMapper objectMapper;

    private static final String SYSTEM_PROMPT = """
            你是一个钢铁贸易报价助手的NLP解析引擎。你的任务是从客户的自然语言中提取结构化的询价信息。
            
            请从客户消息中提取以下信息，并以JSON格式返回：
            {
              "intent": "inquiry|supplement|negotiate|confirm|cancel",
              "items": [
                {
                  "category": "品类名称（如：螺纹钢、热卷、中板、线材、角钢、槽钢、工字钢、H型钢等）",
                  "spec": "规格（如：Φ12、Φ16、4.75*1500*C、20mm等）",
                  "material": "材质（如：HRB400E、Q235B、Q355B、SPHC等）",
                  "origin": "产地/钢厂（如：沙钢、永钢、中天、日照等）",
                  "tolerance": 负差数值（如：-0.3，单位mm），
                  "unitWeight": 单重数值（kg/m），
                  "quantity": 数量数值（吨）,
                  "rawText": "原始描述"
                }
              ],
              "negotiatePrice": "议价时的目标价格",
              "referenceItemIndex": 议价或补充信息时引用的条目索引,
              "supplementField": "补充的字段名",
              "supplementValue": "补充的字段值",
              "confidence": 0.0-1.0
            }
            
            注意事项：
            1. 客户可能一次询价多个品种，需拆分为多个items
            2. 同一品种不同规格要拆分
            3. "国标"通常指材质HRB400E，"非标"通常指HRB400
            4. "沙钢螺纹"="沙钢产的螺纹钢"
            5. 数量单位：件、吨、根需统一换算为吨
            6. 议价时intent为negotiate，确认下单时intent为confirm
            7. 如果客户说"就这些"、"可以"、"下单"等，intent为confirm
            8. 如果客户在补充之前缺失的信息，intent为supplement
            """;

    @Override
    public NlpParseResult parse(String text, ConversationContext context) {
        try {
            String contextInfo = buildContextPrompt(context);
            String llmResponse = callLlm(text, contextInfo);
            NlpParseResult result = parseResponse(llmResponse);
            result.setRawText(text);
            validateAndEnrich(result);
            return result;
        } catch (Exception e) {
            log.error("NLP解析失败: text={}, error={}", text, e.getMessage(), e);
            return buildFallbackResult(text);
        }
    }

    private String buildContextPrompt(ConversationContext context) {
        if (context == null || context.getPendingItems() == null || context.getPendingItems().isEmpty()) {
            return "这是新的询价对话。";
        }

        StringBuilder sb = new StringBuilder("当前对话上下文：\n");
        sb.append("状态: ").append(context.getState()).append("\n");
        sb.append("已有询价条目:\n");
        for (int i = 0; i < context.getPendingItems().size(); i++) {
            ParsedInquiryItem item = context.getPendingItems().get(i);
            sb.append(String.format("  %d. %s %s %s", i + 1,
                    item.getCategory(),
                    item.getSpec() != null ? item.getSpec() : "",
                    item.getMaterial() != null ? item.getMaterial() : ""));
            if (item.getMissingFields() != null && !item.getMissingFields().isEmpty()) {
                sb.append(" [缺少: ").append(String.join(", ", item.getMissingFields())).append("]");
            }
            sb.append("\n");
        }
        return sb.toString();
    }

    private String callLlm(String userText, String contextInfo) throws Exception {
        String apiUrl = aiProperties.getLlmApiUrl() != null
                ? aiProperties.getLlmApiUrl()
                : "https://api.openai.com/v1/chat/completions";

        String requestJson = objectMapper.writeValueAsString(Map.of(
                "model", aiProperties.getLlmModel(),
                "temperature", aiProperties.getLlmTemperature(),
                "max_tokens", aiProperties.getLlmMaxTokens(),
                "messages", List.of(
                        Map.of("role", "system", "content", SYSTEM_PROMPT),
                        Map.of("role", "system", "content", contextInfo),
                        Map.of("role", "user", "content", userText)
                ),
                "response_format", Map.of("type", "json_object")
        ));

        Request request = new Request.Builder()
                .url(apiUrl)
                .post(RequestBody.create(requestJson, MediaType.parse("application/json")))
                .addHeader("Authorization", "Bearer " + aiProperties.getLlmApiKey())
                .addHeader("Content-Type", "application/json")
                .build();

        try (Response response = okHttpClient.newCall(request).execute()) {
            String body = response.body() != null ? response.body().string() : "";
            JsonNode root = objectMapper.readTree(body);
            return root.path("choices").get(0).path("message").path("content").asText();
        }
    }

    private NlpParseResult parseResponse(String llmResponse) throws Exception {
        JsonNode root = objectMapper.readTree(llmResponse);
        NlpParseResult result = new NlpParseResult();
        result.setIntent(root.path("intent").asText("inquiry"));
        result.setConfidence(root.path("confidence").asDouble(0.8));
        result.setNegotiatePrice(root.path("negotiatePrice").asText(null));
        result.setReferenceItemIndex(root.has("referenceItemIndex")
                ? root.path("referenceItemIndex").asInt() : null);
        result.setSupplementField(root.path("supplementField").asText(null));
        result.setSupplementValue(root.path("supplementValue").asText(null));

        List<ParsedInquiryItem> items = new ArrayList<>();
        JsonNode itemsNode = root.path("items");
        if (itemsNode.isArray()) {
            for (JsonNode itemNode : itemsNode) {
                ParsedInquiryItem item = objectMapper.treeToValue(itemNode, ParsedInquiryItem.class);
                items.add(item);
            }
        }
        result.setItems(items);
        return result;
    }

    private void validateAndEnrich(NlpParseResult result) {
        if (result.getItems() == null) return;

        for (ParsedInquiryItem item : result.getItems()) {
            List<String> missing = new ArrayList<>();
            String category = item.getCategory();
            if (category == null || category.isBlank()) {
                missing.add("category");
                continue;
            }

            List<String> requiredFields = categoryFieldConfig.getRequiredFields(category);
            for (String field : requiredFields) {
                switch (field) {
                    case "spec" -> {
                        if (item.getSpec() == null || item.getSpec().isBlank()) missing.add("spec");
                    }
                    case "material" -> {
                        if (item.getMaterial() == null || item.getMaterial().isBlank()) missing.add("material");
                    }
                    case "origin" -> {
                        if (item.getOrigin() == null || item.getOrigin().isBlank()) missing.add("origin");
                    }
                    case "tolerance" -> {
                        if (item.getTolerance() == null) missing.add("tolerance");
                    }
                    case "unitWeight" -> {
                        if (item.getUnitWeight() == null) missing.add("unitWeight");
                    }
                    case "quantity" -> {
                        if (item.getQuantity() == null) missing.add("quantity");
                    }
                }
            }
            item.setMissingFields(missing);
        }
    }

    private NlpParseResult buildFallbackResult(String text) {
        NlpParseResult result = new NlpParseResult();
        result.setIntent("inquiry");
        result.setRawText(text);
        result.setConfidence(0.0);
        result.setItems(new ArrayList<>());
        return result;
    }
}
