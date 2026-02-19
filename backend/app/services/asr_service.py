"""语音识别服务 - 将语音转为文字"""

import base64
import tempfile
import os
import logging
from openai import AsyncOpenAI
from app.core.config import settings

logger = logging.getLogger(__name__)


class ASRService:
    def __init__(self):
        self._openai_client = None

    @property
    def openai_client(self) -> AsyncOpenAI:
        if self._openai_client is None:
            self._openai_client = AsyncOpenAI(
                api_key=settings.OPENAI_API_KEY,
                base_url=settings.OPENAI_BASE_URL,
            )
        return self._openai_client

    async def transcribe(self, voice_data_b64: str, voice_format: str = "wav") -> str:
        """将Base64编码的音频数据转为文字"""
        if settings.ASR_PROVIDER == "openai":
            return await self._transcribe_openai(voice_data_b64, voice_format)
        elif settings.ASR_PROVIDER == "tencent":
            return await self._transcribe_tencent(voice_data_b64, voice_format)
        else:
            raise ValueError(f"不支持的ASR提供商: {settings.ASR_PROVIDER}")

    async def _transcribe_openai(self, voice_data_b64: str, voice_format: str) -> str:
        audio_bytes = base64.b64decode(voice_data_b64)
        suffix = f".{voice_format}"

        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
            tmp.write(audio_bytes)
            tmp_path = tmp.name

        try:
            with open(tmp_path, "rb") as audio_file:
                transcript = await self.openai_client.audio.transcriptions.create(
                    model="whisper-1",
                    file=audio_file,
                    language="zh",
                    prompt="钢材 螺纹钢 热轧卷板 中厚板 HRB400E Q235B 沙钢 永钢 负差 理计",
                )
            return transcript.text
        finally:
            os.unlink(tmp_path)

    async def _transcribe_tencent(self, voice_data_b64: str, voice_format: str) -> str:
        """腾讯云ASR - 需要实际接入时实现"""
        logger.warning("腾讯云ASR尚未实现，返回空文本")
        return ""


asr_service = ASRService()
