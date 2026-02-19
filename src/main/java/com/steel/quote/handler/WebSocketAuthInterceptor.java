package com.steel.quote.handler;

import lombok.extern.slf4j.Slf4j;
import org.springframework.http.server.ServerHttpRequest;
import org.springframework.http.server.ServerHttpResponse;
import org.springframework.http.server.ServletServerHttpRequest;
import org.springframework.stereotype.Component;
import org.springframework.web.socket.WebSocketHandler;
import org.springframework.web.socket.server.HandshakeInterceptor;

import java.util.Map;

@Slf4j
@Component
public class WebSocketAuthInterceptor implements HandshakeInterceptor {

    @Override
    public boolean beforeHandshake(ServerHttpRequest request, ServerHttpResponse response,
                                    WebSocketHandler wsHandler, Map<String, Object> attributes) {
        if (request instanceof ServletServerHttpRequest servletRequest) {
            String sessionId = servletRequest.getServletRequest().getParameter("sessionId");
            String customerId = servletRequest.getServletRequest().getParameter("customerId");

            if (sessionId == null || sessionId.isBlank()) {
                log.warn("WebSocket握手缺少 sessionId");
                return false;
            }

            attributes.put("sessionId", sessionId);
            if (customerId != null && !customerId.isBlank()) {
                attributes.put("customerId", Long.parseLong(customerId));
            }
        }
        return true;
    }

    @Override
    public void afterHandshake(ServerHttpRequest request, ServerHttpResponse response,
                                WebSocketHandler wsHandler, Exception exception) {
        // no-op
    }
}
