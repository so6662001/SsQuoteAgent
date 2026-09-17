"""报价智能体核心数据模型。

所有价格单位为 元/吨（含 13% 增值税），吨位单位为 吨。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import Enum
from typing import Optional


class CustomerTier(str, Enum):
    STRATEGIC = "strategic"  # 战略/长协客户
    REGULAR = "regular"  # 常规老客户
    NEW = "new"  # 新客户/散客
    TARGET = "target"  # 想争取的竞品客户


class PaymentTerm(str, Enum):
    CASH = "cash"  # 现款现货
    NET_30 = "net_30"
    NET_60 = "net_60"
    NET_90 = "net_90"
    BANK_ACCEPTANCE = "bank_acceptance"  # 承兑汇票


PAYMENT_TERM_DAYS = {
    PaymentTerm.CASH: 0,
    PaymentTerm.NET_30: 30,
    PaymentTerm.NET_60: 60,
    PaymentTerm.NET_90: 90,
    PaymentTerm.BANK_ACCEPTANCE: 180,
}


class DeliveryTerm(str, Enum):
    EX_WAREHOUSE = "ex_warehouse"  # 仓库自提
    DELIVERED = "delivered"  # 送到价


@dataclass(frozen=True)
class Product:
    product_id: str
    category: str  # 热卷 / 冷板 / 螺纹钢 ...
    grade: str  # Q235B / Q355B / HRB400E ...
    spec: str  # 3.0*1500*C
    brand: str  # 钢厂
    family_id: str  # 产品族，用于同类比较与客户历史统计

    @property
    def display_name(self) -> str:
        return f"{self.grade} {self.category} {self.spec}（{self.brand}）"


@dataclass(frozen=True)
class Warehouse:
    warehouse_id: str
    name: str
    city: str
    outbound_fee: float  # 出库/装车费 元/吨


@dataclass
class InventoryLot:
    lot_id: str
    warehouse_id: str
    product_id: str
    unit_cost: float  # 实际进货成本 元/吨（含税）
    available_tons: float
    received_on: date
    replacement_cost: Optional[float] = None  # 重置成本，缺省时用市场价代替

    def age_days(self, today: date) -> int:
        return (today - self.received_on).days


@dataclass(frozen=True)
class FreightRate:
    """仓库 → 目的地城市的运费。

    小于起运吨位的订单按整车费用分摊，因此小单单价明显偏高。
    """

    warehouse_id: str
    destination_city: str
    distance_km: float
    rate_per_ton: float  # 整车标准运价 元/吨
    truckload_tons: float = 32.0  # 一车装载吨位
    min_charge_per_trip: float = 0.0  # 不足整车时的最低一车费用

    def freight_per_ton(self, tons: float) -> float:
        if tons <= 0:
            return 0.0
        if tons >= self.truckload_tons or self.min_charge_per_trip <= 0:
            return self.rate_per_ton
        trip_cost = max(self.min_charge_per_trip, self.rate_per_ton * tons)
        return round(trip_cost / tons, 2)


@dataclass
class MarketPrice:
    """产品 × 城市 × 日期 的市场价格快照。"""

    product_id: str
    city: str
    as_of: date
    price_today: float  # 同规格主流品牌当日市场价
    price_7d_avg: float
    price_30d_avg: float
    trend_7d: float  # 近 7 天涨跌 元/吨，正数为涨
    volatility_30d: float  # 近 30 天日均波动 元/吨
    substitute_group_avg: Optional[float] = None  # 同类可替代产品均价
    internal_avg_deal_30d: Optional[float] = None  # 公司近 30 天同品对外成交均价
    internal_deal_tons_30d: float = 0.0


@dataclass
class Customer:
    customer_id: str
    name: str
    city: str
    tier: CustomerTier
    industry: str
    credit_score: int  # 0-100
    default_payment_term: PaymentTerm = PaymentTerm.CASH
    local_market_price: Optional[float] = None  # 客户所在地同规格市场价
    local_short_haul_freight: float = 30.0  # 当地供应商短途运费


@dataclass
class CustomerProductStats:
    """客户 × 产品族 的过去 6 个月滚动统计。

    历史成交价均已折算为"现款自提"口径。核心指标是基差（成交价 - 当日市场价），
    而非绝对均价，因为 6 个月内钢价波动会让绝对均价失去参考意义。
    """

    customer_id: str
    family_id: str
    avg_price_6m: Optional[float] = None
    avg_basis_6m: Optional[float] = None
    min_basis_6m: Optional[float] = None
    max_basis_6m: Optional[float] = None
    deal_count_6m: int = 0
    total_tons_6m: float = 0.0
    last_deal_price: Optional[float] = None
    last_deal_date: Optional[date] = None
    last_deal_basis: Optional[float] = None
    quote_to_deal_ratio_6m: Optional[float] = None
    avg_counter_offer_pct: Optional[float] = None  # 客户平均还价幅度，0.012 = 1.2%

    @property
    def is_dormant(self) -> bool:
        return self.deal_count_6m == 0


@dataclass
class PricingPolicy:
    """按品种 / 客户等级配置的毛利政策与预警阈值。"""

    target_margin: float  # 目标毛利 元/吨
    floor_margin: float  # 毛利底线 元/吨
    monthly_interest_rate: float = 0.01  # 账期资金月息
    bank_acceptance_discount_rate: float = 0.02  # 承兑贴现成本（按票面）
    volatility_premium_factor: float = 0.3  # 风险溢价 = 30 天波动 × 系数
    trend_premium_threshold: float = 50.0  # 7 天涨幅超过此值追加溢价
    trend_premium: float = 20.0
    below_cost_escalation_pct: float = 0.05  # 低于成本线超过 5% 升级为高层审批
    market_deviation_alert_pct: float = 0.02  # 偏离市场价 ±2% 提示
    internal_consistency_alert_pct: float = 0.01  # 低于内部成交均价 1% 提示
    customer_basis_alert: float = 20.0  # 与客户历史基差偏差超过 20 元提示
    retail_surcharge: float = 50.0  # 零售散单加价
    retail_threshold_tons: float = 10.0
    volume_discount_tiers: list[tuple[float, float]] = field(
        default_factory=lambda: [(200.0, 20.0), (50.0, 10.0)]
    )  # (起始吨位, 折扣 元/吨)，从大到小

    def volume_discount(self, tons: float) -> float:
        for threshold, discount in self.volume_discount_tiers:
            if tons >= threshold:
                return discount
        return 0.0


@dataclass
class QuoteRequest:
    customer: Customer
    product: Product
    tons: float
    delivery_term: DeliveryTerm
    payment_term: PaymentTerm
    processing_fee: float = 0.0  # 开平/分条等加工费 元/吨
    processing_loss_rate: float = 0.0  # 加工损耗率
    special_handling_fee: float = 0.0  # 随车吊、夜间送货、长件车辆等附加费
    quote_date: date = field(default_factory=date.today)
