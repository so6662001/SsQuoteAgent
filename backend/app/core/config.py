from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    APP_NAME: str = "钢铁贸易报价机器人"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = True

    DATABASE_URL: str = "sqlite+aiosqlite:///./data/quote_bot.db"

    # OpenAI / LLM 配置（用于NLP解析询价信息）
    LLM_API_KEY: str = ""
    LLM_API_BASE: str = "https://api.openai.com/v1"
    LLM_MODEL: str = "gpt-4o-mini"

    # 语音识别配置
    SPEECH_API_KEY: str = ""
    SPEECH_API_URL: str = ""

    # 企业微信配置
    WECOM_CORP_ID: str = ""
    WECOM_AGENT_ID: str = ""
    WECOM_SECRET: str = ""
    WECOM_TOKEN: str = ""
    WECOM_ENCODING_AES_KEY: str = ""
    WECOM_CALLBACK_URL: str = ""

    # 短信配置
    SMS_API_KEY: str = ""
    SMS_API_URL: str = ""
    SMS_SIGN_NAME: str = "钢铁贸易"
    SMS_TEMPLATE_ID: str = ""

    # 外部订单系统API
    ORDER_SYSTEM_API_URL: str = ""
    ORDER_SYSTEM_API_KEY: str = ""

    # Redis 配置（会话状态管理）
    REDIS_URL: str = "redis://localhost:6379/0"

    # 报价策略配置
    DEFAULT_PROFIT_MARGIN: float = 0.05
    MIN_PROFIT_MARGIN: float = 0.02
    MAX_DISCOUNT_RATE: float = 0.08
    NEGOTIATION_MAX_ROUNDS: int = 3

    # JWT
    SECRET_KEY: str = "steel-quote-bot-secret-key-change-in-production"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24

    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()
