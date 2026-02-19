from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    APP_NAME: str = "钢铁贸易报价机器人"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = True

    DATABASE_URL: str = "sqlite+aiosqlite:///./data/quote_bot.db"

    REDIS_URL: str = "redis://localhost:6379/0"
    SESSION_TTL_SECONDS: int = 3600

    # LLM for NLP parsing
    OPENAI_API_KEY: str = ""
    OPENAI_BASE_URL: str = "https://api.openai.com/v1"
    OPENAI_MODEL: str = "gpt-4o"

    # 语音识别
    ASR_PROVIDER: str = "openai"  # openai / tencent
    TENCENT_ASR_APP_ID: str = ""
    TENCENT_ASR_SECRET_ID: str = ""
    TENCENT_ASR_SECRET_KEY: str = ""

    # 企业微信
    WECOM_CORP_ID: str = ""
    WECOM_AGENT_ID: str = ""
    WECOM_SECRET: str = ""
    WECOM_TOKEN: str = ""
    WECOM_ENCODING_AES_KEY: str = ""
    WECOM_CALLBACK_URL: str = ""

    # 短信
    SMS_PROVIDER: str = "tencent"
    SMS_SECRET_ID: str = ""
    SMS_SECRET_KEY: str = ""
    SMS_APP_ID: str = ""
    SMS_SIGN: str = ""
    SMS_TEMPLATE_ID: str = ""

    # 外部 ERP / 下单系统
    ORDER_API_BASE_URL: str = "http://localhost:8080/api"
    ORDER_API_KEY: str = ""

    # 报价策略
    PROFIT_CUSTOMER_MARGIN: float = 0.08
    PRICE_SENSITIVE_MARGIN: float = 0.03
    MAX_NEGOTIATION_DISCOUNT: float = 0.05
    RECOMMENDATION_COUNT: int = 3

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
    }


settings = Settings()
