"""
语音识别服务
支持多种语音识别后端：
1. OpenAI Whisper API
2. 企业微信语音消息自动转文字
3. 可扩展其他ASR服务
"""
import base64
import tempfile
import os
from typing import Optional
from loguru import logger
import httpx

from app.core.config import settings


async def transcribe_voice(voice_data: str, source: str = "h5") -> Optional[str]:
    """
    将语音数据转换为文字
    voice_data: base64编码的音频数据
    source: 来源（h5 / wecom）
    """
    if source == "wecom":
        return await _transcribe_wecom(voice_data)

    return await _transcribe_with_whisper(voice_data)


async def _transcribe_with_whisper(voice_base64: str) -> Optional[str]:
    """使用OpenAI Whisper API进行语音识别"""
    if not settings.LLM_API_KEY:
        logger.warning("LLM API Key 未配置，无法使用Whisper语音识别")
        return None

    try:
        audio_bytes = base64.b64decode(voice_base64)

        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp.write(audio_bytes)
            tmp_path = tmp.name

        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                with open(tmp_path, "rb") as f:
                    response = await client.post(
                        f"{settings.LLM_API_BASE}/audio/transcriptions",
                        headers={"Authorization": f"Bearer {settings.LLM_API_KEY}"},
                        files={"file": ("audio.wav", f, "audio/wav")},
                        data={"model": "whisper-1", "language": "zh"},
                    )
                result = response.json()
                text = result.get("text", "")
                logger.info(f"语音识别结果: {text}")
                return text if text else None
        finally:
            os.unlink(tmp_path)

    except Exception as e:
        logger.error(f"Whisper语音识别失败: {e}")
        return None


async def _transcribe_wecom(media_id: str) -> Optional[str]:
    """从企业微信获取语音并识别（企业微信可自动转文字）"""
    if not settings.WECOM_CORP_ID:
        logger.warning("企业微信未配置")
        return None

    try:
        access_token = await _get_wecom_access_token()
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(
                f"https://qyapi.weixin.qq.com/cgi-bin/media/get",
                params={"access_token": access_token, "media_id": media_id},
            )
            if response.headers.get("content-type", "").startswith("audio"):
                audio_bytes = response.content
                voice_base64 = base64.b64encode(audio_bytes).decode()
                return await _transcribe_with_whisper(voice_base64)

        return None
    except Exception as e:
        logger.error(f"企业微信语音获取失败: {e}")
        return None


async def _get_wecom_access_token() -> str:
    """获取企业微信access_token"""
    async with httpx.AsyncClient() as client:
        response = await client.get(
            "https://qyapi.weixin.qq.com/cgi-bin/gettoken",
            params={
                "corpid": settings.WECOM_CORP_ID,
                "corpsecret": settings.WECOM_SECRET,
            },
        )
        data = response.json()
        return data["access_token"]
