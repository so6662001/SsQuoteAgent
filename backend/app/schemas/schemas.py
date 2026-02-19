from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum


# ============ 通用 ============

class MessageInput(BaseModel):
    """用户消息输入"""
    session_id: Optional[str] = None
    customer_id: Optional[int] = None
    channel: str = Field(default="h5", description="渠道: wecom / h5")
    message_type: str = Field(default="text", description="消息类型: text / voice")
    content: Optional[str] = Field(default=None, description="文字内容")
    voice_data: Optional[str] = Field(default=None, description="语音数据(base64)")
    wecom_userid: Optional[str] = None


class BotResponse(BaseModel):
    """机器人回复"""
    session_id: str
    status: str
    message: str
    data: Optional[Dict[str, Any]] = None
    suggestions: Optional[List[str]] = None


# ============ 询价相关 ============

class InquiryItem(BaseModel):
    """单个询价商品"""
    category: Optional[str] = Field(default=None, description="品类")
    specification: Optional[str] = Field(default=None, description="规格")
    material: Optional[str] = Field(default=None, description="材质")
    origin: Optional[str] = Field(default=None, description="产地")
    tolerance: Optional[str] = Field(default=None, description="负差要求")
    unit_weight: Optional[float] = Field(default=None, description="单重")
    quantity: Optional[float] = Field(default=None, description="数量(件/根)")
    weight: Optional[float] = Field(default=None, description="重量(吨)")


class InquiryParseResult(BaseModel):
    """询价解析结果"""
    items: List[InquiryItem]
    raw_text: str
    confidence: float = 0.0
    is_complete: bool = False
    missing_fields: Dict[str, List[str]] = {}


# ============ 报价相关 ============

class QuoteItem(BaseModel):
    """单个报价项"""
    category: str
    specification: str
    material: Optional[str] = None
    origin: Optional[str] = None
    tolerance: Optional[str] = None
    unit_weight: Optional[float] = None
    quantity: Optional[float] = None
    weight: Optional[float] = None
    unit_price: float = Field(description="单价(元/吨)")
    total_price: float = Field(description="小计金额")
    inventory_id: int
    stock_available: float
    remark: Optional[str] = None


class QuoteOption(BaseModel):
    """报价方案"""
    option_id: int = Field(description="方案编号 1/2/3")
    option_name: str = Field(description="方案名称")
    option_desc: str = Field(description="方案说明")
    items: List[QuoteItem]
    total_amount: float
    total_weight: float
    is_recommended: bool = False


class QuoteResult(BaseModel):
    """完整报价结果"""
    session_id: str
    options: List[QuoteOption]
    message: str


# ============ 品类配置 ============

class CategoryConfig(BaseModel):
    """品类配置"""
    name: str
    code: str
    required_fields: List[str]
    optional_fields: List[str] = []
    spec_pattern: Optional[str] = None
    aliases: List[str] = []


class CategoryConfigResponse(BaseModel):
    id: int
    name: str
    code: str
    required_fields: List[str]
    optional_fields: List[str]
    spec_pattern: Optional[str]
    aliases: List[str]
    is_active: bool


# ============ 库存 ============

class InventoryCreate(BaseModel):
    category_id: int
    category_name: str
    specification: str
    material: Optional[str] = None
    origin: Optional[str] = None
    tolerance: Optional[str] = None
    unit_weight: Optional[float] = None
    warehouse: Optional[str] = None
    stock_quantity: float
    cost_price: float
    sale_price: float
    min_price: float
    batch_no: Optional[str] = None
    remark: Optional[str] = None


class InventoryResponse(BaseModel):
    id: int
    category_name: str
    specification: str
    material: Optional[str]
    origin: Optional[str]
    tolerance: Optional[str]
    unit_weight: Optional[float]
    stock_quantity: float
    sale_price: float
    is_available: bool

    class Config:
        from_attributes = True


# ============ 客户 ============

class CustomerCreate(BaseModel):
    name: str
    company: Optional[str] = None
    phone: Optional[str] = None
    wecom_userid: Optional[str] = None
    customer_type: str = "new"


class CustomerResponse(BaseModel):
    id: int
    name: str
    company: Optional[str]
    phone: Optional[str]
    customer_type: str
    total_orders: int
    total_amount: float

    class Config:
        from_attributes = True


# ============ 订单 ============

class OrderResponse(BaseModel):
    id: int
    order_no: str
    customer_id: int
    items: Any
    total_amount: float
    total_weight: float
    status: str
    external_order_url: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True


# ============ 企业微信 ============

class WecomMessage(BaseModel):
    """企业微信消息"""
    msg_type: str
    from_user: str
    content: Optional[str] = None
    media_id: Optional[str] = None
    pic_url: Optional[str] = None
