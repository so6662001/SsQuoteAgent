package com.steel.quote.controller;

import com.steel.quote.handler.H5WebSocketHandler;
import com.steel.quote.model.vo.R;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.Map;

@RestController
@RequestMapping("/api/admin")
@RequiredArgsConstructor
public class AdminController {

    private final H5WebSocketHandler h5WebSocketHandler;

    @GetMapping("/status")
    public R<Map<String, Object>> status() {
        return R.ok(Map.of(
                "onlineH5Users", h5WebSocketHandler.getOnlineCount(),
                "serverTime", System.currentTimeMillis()
        ));
    }
}
