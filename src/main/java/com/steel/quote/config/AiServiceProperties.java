package com.steel.quote.config;

import lombok.Data;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.context.annotation.Configuration;

@Data
@Configuration
@ConfigurationProperties(prefix = "steel.ai")
public class AiServiceProperties {

    /** 语音识别(ASR)服务类型: tencent / aliyun / baidu */
    private String asrProvider = "tencent";
    private String asrAppId;
    private String asrSecretId;
    private String asrSecretKey;
    private String asrEndpoint;

    /** LLM 大模型配置 */
    private String llmProvider = "openai";
    private String llmApiKey;
    private String llmApiUrl;
    private String llmModel = "gpt-4o";
    private Double llmTemperature = 0.3;
    private Integer llmMaxTokens = 2000;
}
