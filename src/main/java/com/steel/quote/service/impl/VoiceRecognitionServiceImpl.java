package com.steel.quote.service.impl;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.steel.quote.config.AiServiceProperties;
import com.steel.quote.service.VoiceRecognitionService;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import okhttp3.*;
import org.springframework.stereotype.Service;

import java.util.Base64;
import java.util.concurrent.TimeUnit;

@Slf4j
@Service
@RequiredArgsConstructor
public class VoiceRecognitionServiceImpl implements VoiceRecognitionService {

    private final OkHttpClient okHttpClient;
    private final AiServiceProperties aiProperties;
    private final ObjectMapper objectMapper;

    @Override
    public String recognize(String voiceData, String voiceFormat) {
        try {
            return switch (aiProperties.getAsrProvider()) {
                case "tencent" -> recognizeWithTencent(voiceData, voiceFormat);
                case "aliyun" -> recognizeWithAliyun(voiceData, voiceFormat);
                default -> recognizeWithTencent(voiceData, voiceFormat);
            };
        } catch (Exception e) {
            log.error("语音识别失败: {}", e.getMessage(), e);
            throw new RuntimeException("语音识别失败，请重新发送", e);
        }
    }

    private String recognizeWithTencent(String voiceData, String voiceFormat) throws Exception {
        byte[] audioBytes;
        if (voiceData.startsWith("http")) {
            audioBytes = downloadVoice(voiceData);
        } else {
            audioBytes = Base64.getDecoder().decode(voiceData);
        }

        String base64Audio = Base64.getEncoder().encodeToString(audioBytes);

        String requestBody = objectMapper.writeValueAsString(new java.util.HashMap<>() {{
            put("ProjectId", 0);
            put("SubServiceType", 2);
            put("EngSerViceType", "16k_zh");
            put("SourceType", 1);
            put("VoiceFormat", voiceFormat);
            put("Data", base64Audio);
            put("DataLen", audioBytes.length);
        }});

        String endpoint = aiProperties.getAsrEndpoint() != null
                ? aiProperties.getAsrEndpoint()
                : "https://asr.tencentcloudapi.com";

        Request request = new Request.Builder()
                .url(endpoint)
                .post(RequestBody.create(requestBody, MediaType.parse("application/json")))
                .addHeader("Authorization", buildTencentAuth())
                .addHeader("Content-Type", "application/json")
                .build();

        try (Response response = okHttpClient.newCall(request).execute()) {
            String body = response.body() != null ? response.body().string() : "";
            JsonNode root = objectMapper.readTree(body);
            JsonNode result = root.path("Response").path("Result");
            return result.asText("");
        }
    }

    private String recognizeWithAliyun(String voiceData, String voiceFormat) throws Exception {
        // 阿里云 ASR 实现预留
        log.warn("阿里云ASR暂未实现，使用腾讯云ASR");
        return recognizeWithTencent(voiceData, voiceFormat);
    }

    private byte[] downloadVoice(String url) throws Exception {
        Request request = new Request.Builder().url(url).get().build();
        try (Response response = okHttpClient.newCall(request).execute()) {
            if (response.body() != null) {
                return response.body().bytes();
            }
            throw new RuntimeException("下载语音文件失败");
        }
    }

    private String buildTencentAuth() {
        return "Bearer " + aiProperties.getAsrSecretKey();
    }
}
