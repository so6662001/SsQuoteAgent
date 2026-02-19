"""品类配置模型 - 定义不同钢材品类的询价字段要求"""

from sqlalchemy import Column, Integer, String, Boolean, Text, Float
from app.models.database import Base


class Category(Base):
    """钢材品类"""
    __tablename__ = "categories"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False, unique=True, comment="品类名称，如螺纹钢、热轧卷板")
    code = Column(String(50), nullable=False, unique=True, comment="品类代码")
    aliases = Column(Text, default="", comment="别名，逗号分隔，用于NLP识别")

    require_spec = Column(Boolean, default=True, comment="是否需要规格")
    require_material = Column(Boolean, default=True, comment="是否需要材质")
    require_origin = Column(Boolean, default=False, comment="是否需要产地")
    require_tolerance = Column(Boolean, default=False, comment="是否需要负差/单重要求")
    require_quantity = Column(Boolean, default=True, comment="是否需要数量/重量")

    spec_hint = Column(String(200), default="", comment="规格提示语，如 '请提供直径和长度'")
    material_hint = Column(String(200), default="", comment="材质提示语")
    origin_hint = Column(String(200), default="", comment="产地提示语")
    tolerance_hint = Column(String(200), default="", comment="负差/单重提示语")
    quantity_hint = Column(String(200), default="", comment="数量提示语")

    default_material = Column(String(100), default="", comment="默认材质")
    default_origin = Column(String(100), default="", comment="默认产地")

    is_active = Column(Boolean, default=True)


class Inventory(Base):
    """含销售价格的库存表"""
    __tablename__ = "inventory"

    id = Column(Integer, primary_key=True, autoincrement=True)
    category_code = Column(String(50), nullable=False, index=True, comment="品类代码")
    category_name = Column(String(100), nullable=False, comment="品类名称")
    spec = Column(String(200), nullable=False, comment="规格，如 Φ20*12m")
    material = Column(String(100), default="", comment="材质，如 HRB400E")
    origin = Column(String(100), default="", comment="产地/厂家，如 沙钢")
    tolerance = Column(String(100), default="", comment="负差要求")
    unit_weight = Column(Float, default=0, comment="理论单重 kg/m")

    stock_quantity = Column(Float, default=0, comment="库存数量（吨）")
    warehouse = Column(String(100), default="", comment="仓库")
    cost_price = Column(Float, default=0, comment="成本价 元/吨")
    sale_price = Column(Float, default=0, comment="销售价 元/吨")
    min_sale_price = Column(Float, default=0, comment="最低销售价 元/吨")

    is_available = Column(Boolean, default=True)
    remark = Column(Text, default="")


class Customer(Base):
    """客户信息"""
    __tablename__ = "customers"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(200), nullable=False, comment="客户名称")
    contact = Column(String(100), default="", comment="联系人")
    phone = Column(String(50), default="", comment="手机号")
    wecom_userid = Column(String(100), default="", index=True, comment="企业微信用户ID")

    customer_type = Column(String(50), default="normal", comment="客户类型: profit/price_sensitive/normal")
    credit_level = Column(String(50), default="normal", comment="信用等级")
    purchase_history_summary = Column(Text, default="", comment="采购习惯摘要")
    preferred_origins = Column(Text, default="", comment="偏好产地，逗号分隔")
    avg_order_amount = Column(Float, default=0, comment="平均订单金额")

    is_active = Column(Boolean, default=True)


class Order(Base):
    """订单"""
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_no = Column(String(100), nullable=False, unique=True)
    customer_id = Column(Integer, nullable=False, index=True)
    session_id = Column(String(100), default="", comment="会话ID")

    total_amount = Column(Float, default=0, comment="订单总金额")
    status = Column(String(50), default="pending", comment="pending/confirmed/submitted/completed/cancelled")
    external_order_id = Column(String(200), default="", comment="外部系统订单ID")
    external_order_url = Column(String(500), default="", comment="外部系统订单链接")

    remark = Column(Text, default="")
    created_at = Column(String(50), default="")
    updated_at = Column(String(50), default="")


class OrderItem(Base):
    """订单明细"""
    __tablename__ = "order_items"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(Integer, nullable=False, index=True)
    inventory_id = Column(Integer, nullable=False)

    category_name = Column(String(100), default="")
    spec = Column(String(200), default="")
    material = Column(String(100), default="")
    origin = Column(String(100), default="")
    tolerance = Column(String(100), default="")

    quantity = Column(Float, default=0, comment="数量（吨）")
    unit_price = Column(Float, default=0, comment="单价 元/吨")
    amount = Column(Float, default=0, comment="金额")
    is_recommended = Column(Boolean, default=False, comment="是否为推荐商品")
