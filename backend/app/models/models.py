import datetime
from sqlalchemy import (
    Column, Integer, String, Float, Boolean, Text, DateTime,
    ForeignKey, JSON, Enum as SAEnum
)
from sqlalchemy.orm import relationship
import enum

from app.core.database import Base


class CustomerType(str, enum.Enum):
    """客户类型"""
    PROFIT = "profit"           # 利润型客户
    PRICE_SENSITIVE = "price_sensitive"  # 价格敏感型客户
    NEW = "new"                 # 新客户


class SessionStatus(str, enum.Enum):
    """会话状态"""
    COLLECTING = "collecting"       # 收集询价信息中
    CONFIRMING = "confirming"       # 确认信息中
    QUOTING = "quoting"            # 报价中
    NEGOTIATING = "negotiating"     # 还价谈判中
    ORDERING = "ordering"          # 下单中
    COMPLETED = "completed"        # 已完成
    CANCELLED = "cancelled"        # 已取消


class OrderStatus(str, enum.Enum):
    """订单状态"""
    PENDING = "pending"
    CONFIRMED = "confirmed"
    SUBMITTED = "submitted"
    FAILED = "failed"


# ============ 品类配置 ============

class ProductCategory(Base):
    """钢铁产品品类表"""
    __tablename__ = "product_categories"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False, unique=True, comment="品类名称，如螺纹钢、热轧卷板")
    code = Column(String(50), nullable=False, unique=True, comment="品类代码")
    required_fields = Column(JSON, nullable=False, comment="必填字段列表")
    optional_fields = Column(JSON, nullable=True, comment="选填字段列表")
    spec_pattern = Column(String(200), nullable=True, comment="规格格式说明")
    aliases = Column(JSON, nullable=True, comment="品类别名/同义词列表")
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    inventories = relationship("Inventory", back_populates="category")


# ============ 客户管理 ============

class Customer(Base):
    """客户信息表"""
    __tablename__ = "customers"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False, comment="客户名称")
    company = Column(String(200), nullable=True, comment="公司名称")
    phone = Column(String(20), nullable=True, comment="手机号")
    wecom_userid = Column(String(100), nullable=True, comment="企业微信用户ID")
    customer_type = Column(SAEnum(CustomerType), default=CustomerType.NEW, comment="客户类型")
    credit_level = Column(Integer, default=5, comment="信用等级1-10")
    total_orders = Column(Integer, default=0, comment="历史订单数")
    total_amount = Column(Float, default=0.0, comment="历史成交总金额")
    avg_order_amount = Column(Float, default=0.0, comment="平均订单金额")
    preferred_categories = Column(JSON, nullable=True, comment="偏好品类")
    price_sensitivity = Column(Float, default=0.5, comment="价格敏感度0-1")
    last_order_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

    sessions = relationship("QuoteSession", back_populates="customer")
    orders = relationship("Order", back_populates="customer")


# ============ 库存与价格 ============

class Inventory(Base):
    """含销售价格的库存表"""
    __tablename__ = "inventories"

    id = Column(Integer, primary_key=True, autoincrement=True)
    category_id = Column(Integer, ForeignKey("product_categories.id"), nullable=False)
    category_name = Column(String(100), nullable=False, comment="品类名称")
    specification = Column(String(100), nullable=False, comment="规格，如Φ20")
    material = Column(String(100), nullable=True, comment="材质，如HRB400E")
    origin = Column(String(100), nullable=True, comment="产地/厂家，如沙钢")
    tolerance = Column(String(50), nullable=True, comment="负差要求")
    unit_weight = Column(Float, nullable=True, comment="单重(kg)")
    warehouse = Column(String(100), nullable=True, comment="仓库")
    stock_quantity = Column(Float, default=0, comment="库存数量(吨)")
    cost_price = Column(Float, nullable=False, comment="成本价(元/吨)")
    sale_price = Column(Float, nullable=False, comment="销售基准价(元/吨)")
    min_price = Column(Float, nullable=False, comment="最低售价(元/吨)")
    is_available = Column(Boolean, default=True)
    batch_no = Column(String(100), nullable=True, comment="批次号")
    remark = Column(Text, nullable=True)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

    category = relationship("ProductCategory", back_populates="inventories")


# ============ 会话管理 ============

class QuoteSession(Base):
    """报价会话表 - 管理多轮对话"""
    __tablename__ = "quote_sessions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(String(100), nullable=False, unique=True, comment="会话唯一标识")
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=True)
    channel = Column(String(20), nullable=False, comment="渠道: wecom / h5")
    status = Column(SAEnum(SessionStatus), default=SessionStatus.COLLECTING)
    inquiry_items = Column(JSON, nullable=True, comment="解析后的询价商品列表")
    missing_fields = Column(JSON, nullable=True, comment="待补全字段")
    quote_result = Column(JSON, nullable=True, comment="报价结果")
    negotiation_history = Column(JSON, nullable=True, comment="还价历史")
    negotiation_round = Column(Integer, default=0, comment="还价轮次")
    messages = Column(JSON, nullable=True, comment="完整对话记录")
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)
    expired_at = Column(DateTime, nullable=True)

    customer = relationship("Customer", back_populates="sessions")
    orders = relationship("Order", back_populates="session")


# ============ 订单 ============

class Order(Base):
    """订单表"""
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_no = Column(String(50), nullable=False, unique=True, comment="订单号")
    session_id = Column(Integer, ForeignKey("quote_sessions.id"), nullable=False)
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=False)
    items = Column(JSON, nullable=False, comment="订单明细")
    total_amount = Column(Float, nullable=False, comment="订单总金额")
    total_weight = Column(Float, nullable=False, comment="总重量(吨)")
    status = Column(SAEnum(OrderStatus), default=OrderStatus.PENDING)
    external_order_id = Column(String(100), nullable=True, comment="外部系统订单ID")
    external_order_url = Column(String(500), nullable=True, comment="外部系统订单链接")
    remark = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

    session = relationship("QuoteSession", back_populates="orders")
    customer = relationship("Customer", back_populates="orders")
