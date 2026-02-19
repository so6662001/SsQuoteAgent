package com.steel.quote.service.impl;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.steel.quote.config.WeChatWorkProperties;
import com.steel.quote.service.WeChatWorkService;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import okhttp3.*;
import org.springframework.data.redis.core.RedisTemplate;
import org.springframework.stereotype.Service;

import java.util.Map;
import java.util.concurrent.TimeUnit;

@Slf4j
@Service
@RequiredArgsConstructor
public class WeChatWorkServiceImpl implements WeChatWorkService {

    private static final String TOKEN_KEY = "steel:wechat:access_token";
    private static final String BASE_URL = "https://qyapi.weixin.qq.com/cgi-bin";

    private final WeChatWorkProperties properties;
    private final OkHttpClient okHttpClient;
    private final ObjectMapper objectMapper;
    private final RedisTemplate<String, Object> redisTemplate;

    @Override
    public String getAccessToken() {
        Object cached = redisTemplate.opsForValue().get(TOKEN_KEY);
        if (cached != null) {
            return cached.toString();
        }

        try {
            String url = String.format("%s/gettoken?corpid=%s&corpsecret=%s",
                    BASE_URL, properties.getCorpId(), properties.getSecret());

            Request request = new Request.Builder().url(url).get().build();
            try (Response response = okHttpClient.newCall(request).execute()) {
                String body = response.body() != null ? response.body().string() : "";
                JsonNode root = objectMapper.readTree(body);
                String token = root.path("access_token").asText();
                long expiresIn = root.path("expires_in").asLong(7200);

                redisTemplate.opsForValue().set(TOKEN_KEY, token, expiresIn - 200, TimeUnit.SECONDS);
                return token;
            }
        } catch (Exception e) {
            log.error("获取企业微信 access_token 失败", e);
            throw new RuntimeException("获取企业微信 access_token 失败", e);
        }
    }

    @Override
    public void sendTextMessage(String userId, String content) {
        try {
            String token = getAccessToken();
            String url = BASE_URL + "/message/send?access_token=" + token;

            Map<String, Object> payload = Map.of(
                    "touser", userId,
                    "msgtype", "text",
                    "agentid", Integer.parseInt(properties.getAgentId()),
                    "text", Map.of("content", content)
            );

            doPost(url, payload);
        } catch (Exception e) {
            log.error("发送企业微信文字消息失败: userId={}", userId, e);
        }
    }

    @Override
    public void sendMarkdownMessage(String userId, String content) {
        try {
            String token = getAccessToken();
            String url = BASE_URL + "/message/send?access_token=" + token;

            Map<String, Object> payload = Map.of(
                    "touser", userId,
                    "msgtype", "markdown",
                    "agentid", Integer.parseInt(properties.getAgentId()),
                    "markdown", Map.of("content", content)
            );

            doPost(url, payload);
        } catch (Exception e) {
            log.error("发送企业微信Markdown消息失败: userId={}", userId, e);
        }
    }

    @Override
    public byte[] downloadMedia(String mediaId) {
        try {
            String token = getAccessToken();
            String url = String.format("%s/media/get?access_token=%s&media_id=%s", BASE_URL, token, mediaId);

            Request request = new Request.Builder().url(url).get().build();
            try (Response response = okHttpClient.newCall(request).execute()) {
                if (response.body() != null) {
                    return response.body().bytes();
                }
            }
        } catch (Exception e) {
            log.error("下载企业微信媒体文件失败: mediaId={}", mediaId, e);
        }
        return new byte[0];
    }

    @Override
    public String verifyCallback(String msgSignature, String timestamp, String nonce, String echoStr) {
        // 企业微信回调URL验证：简化实现，实际需要用 WXBizMsgCrypt 库
        log.info("验证企业微信回调: timestamp={}, nonce={}", timestamp, nonce);
        return echoStr;
    }

    @Override
    public String decryptMessage(String msgSignature, String timestamp, String nonce, String postData) {
        // 解密企业微信回调消息：简化实现，实际需要用 WXBizMsgCrypt 库
        log.info("解密企业微信消息");
        return postData;
    }

    private void doPost(String url, Map<String, Object> payload) throws Exception {
        String json = objectMapper.writeValueAsString(payload);
        Request request = new Request.Builder()
                .url(url)
                .post(RequestBody.create(json, MediaType.parse("application/json")))
                .build();

        try (Response response = okHttpClient.newCall(request).execute()) {
            String body = response.body() != null ? response.body().string() : "";
            JsonNode root = objectMapper.readTree(body);
            int errcode = root.path("errcode").asInt();
            if (errcode != 0) {
                log.error("企业微信API调用失败: errcode={}, errmsg={}", errcode, root.path("errmsg").asText());
            }
        }
    }
}
