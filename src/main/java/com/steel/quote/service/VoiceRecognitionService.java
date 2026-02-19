package com.steel.quote.service;

/**
 * 语音识别服务（ASR），将语音转为文字
 */
public interface VoiceRecognitionService {

    /**
     * 将语音数据转换为文字
     *
     * @param voiceData   语音数据（Base64编码或URL）
     * @param voiceFormat 格式：amr, wav, mp3
     * @return 识别后的文字
     */
    String recognize(String voiceData, String voiceFormat);
}
