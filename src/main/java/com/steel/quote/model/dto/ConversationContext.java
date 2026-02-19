package com.steel.quote.model.dto;

import com.steel.quote.model.enums.ConversationState;
import lombok.Data;

import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;

@Data
public class ConversationContext {

    private Long conversationId;

    private Long customerId;

    private ConversationState state;

    /** 当前询价的待确认条目列表 */
    private List<ParsedInquiryItem> pendingItems = new ArrayList<>();

    /** 当前正在补充信息的条目索引 */
    private Integer currentSupplementIndex;

    /** 当前询价关联的报价单ID */
    private Long quoteOrderId;

    /** 已生成的报价方案列表 */
    private List<PricingPlan> pricingPlans;

    /** 议价轮次 */
    private Integer negotiationRound = 0;

    /** 最大议价轮次 */
    private static final int MAX_NEGOTIATION_ROUNDS = 5;

    private LocalDateTime lastActiveTime;

    public boolean canNegotiate() {
        return negotiationRound < MAX_NEGOTIATION_ROUNDS;
    }

    public void addItem(ParsedInquiryItem item) {
        if (pendingItems == null) {
            pendingItems = new ArrayList<>();
        }
        pendingItems.add(item);
    }

    public void mergeItems(List<ParsedInquiryItem> newItems) {
        if (pendingItems == null) {
            pendingItems = new ArrayList<>();
        }
        for (ParsedInquiryItem newItem : newItems) {
            boolean merged = false;
            for (int i = 0; i < pendingItems.size(); i++) {
                ParsedInquiryItem existing = pendingItems.get(i);
                if (isSameProduct(existing, newItem)) {
                    existing.setQuantity(
                            existing.getQuantity().add(newItem.getQuantity()));
                    merged = true;
                    break;
                }
            }
            if (!merged) {
                pendingItems.add(newItem);
            }
        }
    }

    private boolean isSameProduct(ParsedInquiryItem a, ParsedInquiryItem b) {
        return strEquals(a.getCategory(), b.getCategory())
                && strEquals(a.getSpec(), b.getSpec())
                && strEquals(a.getMaterial(), b.getMaterial())
                && strEquals(a.getOrigin(), b.getOrigin());
    }

    private boolean strEquals(String a, String b) {
        if (a == null && b == null) return true;
        if (a == null || b == null) return false;
        return a.equals(b);
    }
}
