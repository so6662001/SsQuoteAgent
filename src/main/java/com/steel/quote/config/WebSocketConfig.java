package com.steel.quote.config;

import com.steel.quote.handler.H5WebSocketHandler;
import com.steel.quote.handler.WebSocketAuthInterceptor;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.socket.config.annotation.EnableWebSocket;
import org.springframework.web.socket.config.annotation.WebSocketConfigurer;
import org.springframework.web.socket.config.annotation.WebSocketHandlerRegistry;

@Configuration
@EnableWebSocket
public class WebSocketConfig implements WebSocketConfigurer {

    private final H5WebSocketHandler h5WebSocketHandler;
    private final WebSocketAuthInterceptor authInterceptor;

    public WebSocketConfig(H5WebSocketHandler h5WebSocketHandler,
                           WebSocketAuthInterceptor authInterceptor) {
        this.h5WebSocketHandler = h5WebSocketHandler;
        this.authInterceptor = authInterceptor;
    }

    @Override
    public void registerWebSocketHandlers(WebSocketHandlerRegistry registry) {
        registry.addHandler(h5WebSocketHandler, "/ws/chat")
                .addInterceptors(authInterceptor)
                .setAllowedOrigins("*");
    }
}
