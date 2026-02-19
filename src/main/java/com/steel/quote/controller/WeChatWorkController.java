package com.steel.quote.controller;

import com.steel.quote.model.dto.InquiryRequest;
import com.steel.quote.model.enums.ChannelType;
import com.steel.quote.model.enums.MessageType;
import com.steel.quote.model.vo.QuoteResponseVO;
import com.steel.quote.service.InquiryOrchestratorService;
import com.steel.quote.service.MessageDispatchService;
import com.steel.quote.service.WeChatWorkService;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.web.bind.annotation.*;

import java.util.concurrent.Executor;

@Slf4j
@RestController
@RequestMapping("/api/wechat")
@RequiredArgsConstructor
public class WeChatWorkController {

    private final WeChatWorkService weChatWorkService;
    private final InquiryOrchestratorService inquiryOrchestratorService;
    private final MessageDispatchService messageDispatchService;
    private final Executor inquiryExecutor;

    /**
     * 企业微信回调URL验证（GET请求）
     */
    @GetMapping("/callback")
    public String verifyCallback(@RequestParam("msg_signature") String msgSignature,
                                  @RequestParam String timestamp,
                                  @RequestParam String nonce,
                                  @RequestParam String echostr) {
        return weChatWorkService.verifyCallback(msgSignature, timestamp, nonce, echostr);
    }

    /**
     * 企业微信消息回调（POST请求）
     */
    @PostMapping("/callback")
    public String handleCallback(@RequestParam("msg_signature") String msgSignature,
                                  @RequestParam String timestamp,
                                  @RequestParam String nonce,
                                  @RequestBody String postData) {

        String decrypted = weChatWorkService.decryptMessage(msgSignature, timestamp, nonce, postData);
        log.info("收到企业微信消息: {}", decrypted);

        inquiryExecutor.execute(() -> {
            try {
                WeChatMessage msg = parseWeChatMessage(decrypted);
                if (msg == null) return;

                InquiryRequest request = new InquiryRequest();
                request.setChannelType(ChannelType.WECHAT_WORK);
                request.setChannelId(msg.fromUser);

                if ("voice".equals(msg.msgType)) {
                    byte[] voiceBytes = weChatWorkService.downloadMedia(msg.mediaId);
                    String voiceBase64 = java.util.Base64.getEncoder().encodeToString(voiceBytes);
                    request.setMessageType(MessageType.VOICE);
                    request.setVoiceData(voiceBase64);
                    request.setVoiceFormat("amr");
                } else {
                    request.setMessageType(MessageType.TEXT);
                    request.setTextContent(msg.content);
                }

                QuoteResponseVO response = inquiryOrchestratorService.handleInquiry(request);
                messageDispatchService.sendQuoteResponse(msg.fromUser, ChannelType.WECHAT_WORK, response);

            } catch (Exception e) {
                log.error("处理企业微信消息异常", e);
            }
        });

        return "success";
    }

    private WeChatMessage parseWeChatMessage(String xml) {
        try {
            WeChatMessage msg = new WeChatMessage();
            msg.fromUser = extractXmlValue(xml, "FromUserName");
            msg.msgType = extractXmlValue(xml, "MsgType");
            msg.content = extractXmlValue(xml, "Content");
            msg.mediaId = extractXmlValue(xml, "MediaId");
            return msg;
        } catch (Exception e) {
            log.error("解析企业微信消息失败", e);
            return null;
        }
    }

    private String extractXmlValue(String xml, String tag) {
        String startTag = "<" + tag + ">";
        String cdataStart = "<" + tag + "><![CDATA[";
        String cdataEnd = "]]></" + tag + ">";
        String endTag = "</" + tag + ">";

        if (xml.contains(cdataStart)) {
            int start = xml.indexOf(cdataStart) + cdataStart.length();
            int end = xml.indexOf(cdataEnd);
            if (start > 0 && end > start) return xml.substring(start, end);
        }

        int start = xml.indexOf(startTag);
        int end = xml.indexOf(endTag);
        if (start >= 0 && end > start) {
            return xml.substring(start + startTag.length(), end);
        }
        return null;
    }

    private static class WeChatMessage {
        String fromUser;
        String msgType;
        String content;
        String mediaId;
    }
}
