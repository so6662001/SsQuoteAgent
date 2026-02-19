package com.steel.quote.config;

import lombok.Data;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.context.annotation.Configuration;

@Data
@Configuration
@ConfigurationProperties(prefix = "steel.wechat-work")
public class WeChatWorkProperties {

    private String corpId;
    private String agentId;
    private String secret;
    private String token;
    private String encodingAesKey;
    private String callbackUrl;
}
