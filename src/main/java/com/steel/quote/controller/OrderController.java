package com.steel.quote.controller;

import com.steel.quote.model.vo.R;
import com.steel.quote.service.OrderService;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.web.bind.annotation.*;

@Slf4j
@RestController
@RequestMapping("/api/order")
@RequiredArgsConstructor
public class OrderController {

    private final OrderService orderService;

    /**
     * 更新报价状态（提供给外部系统回调使用）
     */
    @PostMapping("/{quoteOrderId}/status")
    public R<Void> updateStatus(@PathVariable Long quoteOrderId, @RequestParam String status) {
        orderService.updateQuoteStatus(quoteOrderId, status);
        return R.ok();
    }
}
