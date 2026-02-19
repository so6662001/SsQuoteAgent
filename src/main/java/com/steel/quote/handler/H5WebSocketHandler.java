package com.steel.quote.handler;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.steel.quote.model.dto.InquiryRequest;
import com.steel.quote.model.enums.ChannelType;
import com.steel.quote.model.enums.MessageType;
import com.steel.quote.model.vo.QuoteResponseVO;
import com.steel.quote.service.InquiryOrchestratorService;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Component;
import org.springframework.web.socket.CloseStatus;
import org.springframework.web.socket.TextMessage;
import org.springframework.web.socket.WebSocketSession;
import org.springframework.web.socket.handler.TextWebSocketHandler;

import java.io.IOException;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.Executor;

@Slf4j
@Component
@RequiredArgsConstructor
public class H5WebSocketHandler extends TextWebSocketHandler {

    private final InquiryOrchestratorService inquiryOrchestratorService;
    private final ObjectMapper objectMapper;
    private final Executor inquiryExecutor;

    private static final Map<String, WebSocketSession> SESSION_MAP = new ConcurrentHashMap<>();

    @Override
    public void afterConnectionEstablished(WebSocketSession session) {
        String sessionId = getSessionId(session);
        SESSION_MAP.put(sessionId, session);
        log.info("H5 WebSocket已连接: sessionId={}", sessionId);
    }

    @Override
    protected void handleTextMessage(WebSocketSession session, TextMessage message) {
        String sessionId = getSessionId(session);

        inquiryExecutor.execute(() -> {
            try {
                JsonNode root = objectMapper.readTree(message.getPayload());
                String type = root.path("type").asText("text");

                InquiryRequest request = new InquiryRequest();
                request.setChannelType(ChannelType.H5);
                request.setChannelId(sessionId);

                if ("voice".equals(type)) {
                    request.setMessageType(MessageType.VOICE);
                    request.setVoiceData(root.path("voiceData").asText());
                    request.setVoiceFormat(root.path("voiceFormat").asText("wav"));
                } else {
                    request.setMessageType(MessageType.TEXT);
                    request.setTextContent(root.path("content").asText());
                }

                Object customerId = session.getAttributes().get("customerId");
                if (customerId != null) {
                    request.setCustomerId((Long) customerId);
                }

                QuoteResponseVO response = inquiryOrchestratorService.handleInquiry(request);

                String responseJson = objectMapper.writeValueAsString(Map.of(
                        "type", "bot_response",
                        "data", response
                ));
                session.sendMessage(new TextMessage(responseJson));

            } catch (Exception e) {
                log.error("处理H5消息失败: sessionId={}", sessionId, e);
                try {
                    String errorJson = objectMapper.writeValueAsString(Map.of(
                            "type", "error",
                            "message", "处理消息失败，请重试"
                    ));
                    session.sendMessage(new TextMessage(errorJson));
                } catch (IOException ex) {
                    log.error("发送错误消息失败", ex);
                }
            }
        });
    }

    @Override
    public void afterConnectionClosed(WebSocketSession session, CloseStatus status) {
        String sessionId = getSessionId(session);
        SESSION_MAP.remove(sessionId);
        log.info("H5 WebSocket已断开: sessionId={}, status={}", sessionId, status);
    }

    @Override
    public void handleTransportError(WebSocketSession session, Throwable exception) {
        String sessionId = getSessionId(session);
        log.error("H5 WebSocket传输错误: sessionId={}", sessionId, exception);
        SESSION_MAP.remove(sessionId);
    }

    public void sendMessage(String sessionId, String content) {
        WebSocketSession session = SESSION_MAP.get(sessionId);
        if (session != null && session.isOpen()) {
            try {
                String json = objectMapper.writeValueAsString(Map.of(
                        "type", "bot_message",
                        "content", content
                ));
                session.sendMessage(new TextMessage(json));
            } catch (IOException e) {
                log.error("发送H5消息失败: sessionId={}", sessionId, e);
            }
        }
    }

    public int getOnlineCount() {
        return SESSION_MAP.size();
    }

    private String getSessionId(WebSocketSession session) {
        Object sessionId = session.getAttributes().get("sessionId");
        return sessionId != null ? sessionId.toString() : session.getId();
    }
}
