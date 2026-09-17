"""分层报价计算与多仓库方案比较。

报价 = 库存成本 + 加工 + 出库 + 运费 + 资金成本 + 风险溢价 + 目标毛利 - 数量折扣 (+ 零售加价)
每一项单独保留，便于对内解释、对外拆分。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, Optional

from .models import (
    PAYMENT_TERM_DAYS,
    Customer,
    DeliveryTerm,
    FreightRate,
    InventoryLot,
    MarketPrice,
    PaymentTerm,
    PricingPolicy,
    QuoteRequest,
    Warehouse,
)


@dataclass
class CostLines:
    """一次报价对应的各条成本线（元/吨），报价时快照留存用于审计。"""

    purchase_cost: float  # 采购成本线
    full_cost: float  # 完全成本线 = 采购 + 加工 + 出库 + 运费 + 资金 + 附加
    replacement_cost: float  # 重置成本线（口径与完全成本一致：重置进货价 + 其余费用）
    floor_line: float  # 毛利底线 = 完全成本 + 最低毛利
    target_line: float  # 目标毛利线 = 完全成本 + 目标毛利


@dataclass
class PriceBreakdown:
    purchase_cost: float
    processing_fee: float
    processing_loss: float
    outbound_fee: float
    freight: float
    special_handling: float
    finance_cost: float
    risk_premium: float
    target_margin: float
    volume_discount: float
    retail_surcharge: float

    @property
    def full_cost(self) -> float:
        return round(
            self.purchase_cost
            + self.processing_fee
            + self.processing_loss
            + self.outbound_fee
            + self.freight
            + self.special_handling
            + self.finance_cost,
            2,
        )

    @property
    def suggested_price(self) -> float:
        return round(
            self.full_cost
            + self.risk_premium
            + self.target_margin
            - self.volume_discount
            + self.retail_surcharge,
            2,
        )

    def as_rows(self) -> list[tuple[str, float]]:
        return [
            ("库存成本", self.purchase_cost),
            ("加工费", self.processing_fee),
            ("加工损耗", self.processing_loss),
            ("出库费", self.outbound_fee),
            ("运费", self.freight),
            ("附加费", self.special_handling),
            ("资金成本", self.finance_cost),
            ("风险溢价", self.risk_premium),
            ("目标毛利", self.target_margin),
            ("数量折扣", -self.volume_discount),
            ("零售加价", self.retail_surcharge),
        ]


@dataclass
class QuoteOption:
    warehouse: Warehouse
    lot: InventoryLot
    distance_km: float
    breakdown: PriceBreakdown
    cost_lines: CostLines
    lot_age_days: int
    notes: list[str] = field(default_factory=list)

    @property
    def delivered_price(self) -> float:
        return self.breakdown.suggested_price

    @property
    def ex_warehouse_price(self) -> float:
        return round(self.delivered_price - self.breakdown.freight - self.breakdown.special_handling, 2)

    def competitiveness_gap(self, customer: Customer) -> Optional[float]:
        """相对"客户当地市场价 + 当地短途运费"的差额，正数表示我方偏贵。"""
        competitor = local_competitor_price(customer)
        if competitor is None:
            return None
        return round(self.delivered_price - competitor, 2)


def finance_cost_per_ton(base_price: float, payment_term: PaymentTerm, policy: PricingPolicy) -> float:
    days = PAYMENT_TERM_DAYS[payment_term]
    if payment_term == PaymentTerm.BANK_ACCEPTANCE:
        return round(base_price * policy.bank_acceptance_discount_rate, 2)
    return round(base_price * policy.monthly_interest_rate * days / 30, 2)


def risk_premium_per_ton(market: MarketPrice, policy: PricingPolicy) -> float:
    premium = market.volatility_30d * policy.volatility_premium_factor
    if market.trend_7d >= policy.trend_premium_threshold:
        premium += policy.trend_premium
    return round(premium, 2)


def quote_validity_days(market: MarketPrice, policy: PricingPolicy) -> int:
    if abs(market.trend_7d) >= policy.trend_premium_threshold:
        return 1
    if market.volatility_30d >= 30:
        return 2
    return 3


def build_option(
    request: QuoteRequest,
    warehouse: Warehouse,
    lot: InventoryLot,
    freight: FreightRate,
    market: MarketPrice,
    policy: PricingPolicy,
) -> QuoteOption:
    delivered = request.delivery_term == DeliveryTerm.DELIVERED
    freight_per_ton = freight.freight_per_ton(request.tons) if delivered else 0.0
    special = request.special_handling_fee if delivered else 0.0
    processing_loss = round(lot.unit_cost * request.processing_loss_rate, 2)

    pre_finance_base = lot.unit_cost + request.processing_fee + processing_loss + warehouse.outbound_fee + freight_per_ton + special
    finance = finance_cost_per_ton(pre_finance_base, request.payment_term, policy)

    tons = request.tons
    breakdown = PriceBreakdown(
        purchase_cost=lot.unit_cost,
        processing_fee=request.processing_fee,
        processing_loss=processing_loss,
        outbound_fee=warehouse.outbound_fee,
        freight=freight_per_ton,
        special_handling=special,
        finance_cost=finance,
        risk_premium=risk_premium_per_ton(market, policy),
        target_margin=policy.target_margin,
        volume_discount=policy.volume_discount(tons),
        retail_surcharge=policy.retail_surcharge if tons < policy.retail_threshold_tons else 0.0,
    )

    replacement_unit = lot.replacement_cost if lot.replacement_cost is not None else market.price_today
    other_costs = breakdown.full_cost - lot.unit_cost
    cost_lines = CostLines(
        purchase_cost=lot.unit_cost,
        full_cost=breakdown.full_cost,
        replacement_cost=round(replacement_unit + other_costs, 2),
        floor_line=round(breakdown.full_cost + policy.floor_margin, 2),
        target_line=round(breakdown.full_cost + policy.target_margin, 2),
    )

    option = QuoteOption(
        warehouse=warehouse,
        lot=lot,
        distance_km=freight.distance_km,
        breakdown=breakdown,
        cost_lines=cost_lines,
        lot_age_days=lot.age_days(request.quote_date),
    )
    if lot.available_tons < tons:
        option.notes.append(f"该仓可用量 {lot.available_tons:.0f} 吨不足本单 {tons:.0f} 吨，需拼仓或补货")
    if option.lot_age_days >= 45:
        option.notes.append(f"库龄 {option.lot_age_days} 天，属呆滞库存，可考虑让利出清")
    return option


def build_options(
    request: QuoteRequest,
    warehouses: Iterable[Warehouse],
    lots: Iterable[InventoryLot],
    freight_rates: Iterable[FreightRate],
    market: MarketPrice,
    policy: PricingPolicy,
) -> list[QuoteOption]:
    wh_by_id = {w.warehouse_id: w for w in warehouses}
    freight_by_wh = {
        (f.warehouse_id, f.destination_city): f for f in freight_rates
    }
    options: list[QuoteOption] = []
    for lot in lots:
        if lot.product_id != request.product.product_id or lot.available_tons <= 0:
            continue
        warehouse = wh_by_id.get(lot.warehouse_id)
        freight = freight_by_wh.get((lot.warehouse_id, request.customer.city))
        if warehouse is None or freight is None:
            continue
        options.append(build_option(request, warehouse, lot, freight, market, policy))
    # 优先可满足全量的仓库，其次按送到价从低到高
    options.sort(key=lambda o: (o.lot.available_tons < request.tons, o.delivered_price))
    return options


def local_competitor_price(customer: Customer) -> Optional[float]:
    if customer.local_market_price is None:
        return None
    return round(customer.local_market_price + customer.local_short_haul_freight, 2)
