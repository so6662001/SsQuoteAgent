"""报价相关的数据传输对象"""

from pydantic import BaseModel, Field
from typing import Optional
from enum import Enum


class ChannelType(str, Enum):
    WECOM = "wecom"
    H5 = "h5"


class MessageType(str, Enum):
    TEXT = "text"
    VOICE = "voice"


class SessionState(str, Enum):
    IDLE = "idle"
    COLLECTING = "collecting"           # 收集询价信息
    AWAITING_SUPPLEMENT = "awaiting_supplement"  # 等待补充信息
    QUOTING = "quoting"                 # 报价中
    NEGOTIATING = "negotiating"         # 还价中
    CONFIRMING = "confirming"           # 确认下单
    COMPLETED = "completed"             # 完成


class InquiryItem(BaseModel):
    """单条询价项"""
    category: Optional[str] = Field(None, description="品类")
    spec: Optional[str] = Field(None, description="规格")
    material: Optional[str] = Field(None, description="材质")
    origin: Optional[str] = Field(None, description="产地")
    tolerance: Optional[str] = Field(None, description="负差/单重要求")
    quantity: Optional[float] = Field(None, description="数量(吨)")
    quantity_unit: Optional[str] = Field(None, description="单位: 吨/根/件/米")


class InquiryParseResult(BaseModel):
    """NLP解析结果"""
    items: list[InquiryItem] = Field(default_factory=list)
    is_negotiation: bool = Field(False, description="是否为还价")
    negotiation_price: Optional[float] = Field(None, description="还价价格")
    is_confirmation: bool = Field(False, description="是否为下单确认")
    is_greeting: bool = Field(False, description="是否为寒暄")
    raw_text: str = ""
    confidence: float = 0.0


class QuoteOption(BaseModel):
    """报价选项"""
    option_label: str = Field("", description="选项标签: A/B/C")
    inventory_id: int = 0
    category_name: str = ""
    spec: str = ""
    material: str = ""
    origin: str = ""
    tolerance: str = ""
    stock_quantity: float = 0
    unit_price: float = 0
    quantity: float = 0
    total_amount: float = 0
    is_exact_match: bool = True
    match_score: float = 0
    remark: str = ""


class QuoteResult(BaseModel):
    """报价结果"""
    inquiry_item: InquiryItem
    options: list[QuoteOption] = Field(default_factory=list)
    message: str = ""


class SessionData(BaseModel):
    """会话数据"""
    session_id: str = ""
    customer_id: Optional[int] = None
    channel: ChannelType = ChannelType.H5
    state: SessionState = SessionState.IDLE
    inquiry_items: list[InquiryItem] = Field(default_factory=list)
    pending_fields: dict = Field(default_factory=dict)
    current_item_index: int = 0
    quote_results: list[QuoteResult] = Field(default_factory=list)
    selected_options: dict = Field(default_factory=dict)
    negotiation_round: int = 0
    max_negotiation_rounds: int = 3
    conversation_history: list[dict] = Field(default_factory=list)


class IncomingMessage(BaseModel):
    """入站消息"""
    session_id: str = ""
    channel: ChannelType = ChannelType.H5
    message_type: MessageType = MessageType.TEXT
    content: Optional[str] = None
    voice_data: Optional[str] = Field(None, description="Base64编码的音频数据")
    voice_format: Optional[str] = Field("wav", description="音频格式")
    customer_id: Optional[int] = None
    wecom_userid: Optional[str] = None


class BotReply(BaseModel):
    """机器人回复"""
    session_id: str = ""
    message: str = ""
    quote_results: list[QuoteResult] = Field(default_factory=list)
    state: SessionState = SessionState.IDLE
    order_url: Optional[str] = None
    order_no: Optional[str] = None
