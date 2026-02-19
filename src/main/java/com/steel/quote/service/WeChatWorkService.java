package com.steel.quote.service;

/**
 * 企业微信服务：处理企业微信的消息收发
 */
public interface WeChatWorkService {

    /**
     * 获取 access_token
     */
    String getAccessToken();

    /**
     * 发送文字消息
     */
    void sendTextMessage(String userId, String content);

    /**
     * 发送 markdown 消息（用于报价单展示）
     */
    void sendMarkdownMessage(String userId, String content);

    /**
     * 下载语音文件
     */
    byte[] downloadMedia(String mediaId);

    /**
     * 验证回调 URL
     */
    String verifyCallback(String msgSignature, String timestamp, String nonce, String echoStr);

    /**
     * 解密回调消息
     */
    String decryptMessage(String msgSignature, String timestamp, String nonce, String postData);
}
