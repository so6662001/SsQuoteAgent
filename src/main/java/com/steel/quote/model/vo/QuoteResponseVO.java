package com.steel.quote.model.vo;

import com.steel.quote.model.dto.PricingPlan;
import lombok.Data;

import java.util.List;

@Data
public class QuoteResponseVO {

    private Long quoteOrderId;

    private List<PricingPlan> plans;

    /** 机器人回复消息 */
    private String botMessage;

    /** 是否需要客户进一步提供信息 */
    private boolean needMoreInfo;

    /** 缺少信息的提示语 */
    private String missingInfoPrompt;

    /** 是否报价完成 */
    private boolean quoteReady;

    /** 是否订单已创建 */
    private boolean orderCreated;

    /** 外部订单链接 */
    private String orderUrl;
}
