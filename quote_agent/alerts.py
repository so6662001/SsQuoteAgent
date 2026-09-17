"""报价预警规则引擎。

对"业务员拟报价"做四类校验，输出结构化预警：
1. 成本线分级预警（提示 / 需审批 / 强预警 / 高层审批 / 重置成本预警）
2. 客户过去 6 个月成交习惯对比（基差偏差、沉睡客户、预计还价）
3. 市场价对比（同规格市场价、同类替代品均价、内部同品成交均价、客户当地竞争价）
4. "以量换价"盈亏平衡校验
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional

from .models import Customer, CustomerProductStats, MarketPrice, PricingPolicy
from .pricing import QuoteOption, local_competitor_price


class AlertLevel(str, Enum):
    INFO = "info"  # 提示，允许提交
    MANAGER_APPROVAL = "manager_approval"  # 需销售经理审批
    STRATEGIC_CONFIRM = "strategic_confirm"  # 强预警：必须选择战略理由 + 经理审批
    EXECUTIVE_APPROVAL = "executive_approval"  # 高层审批：战略理由 + 补偿方案 + 总经理审批


LEVEL_ORDER = {
    AlertLevel.INFO: 0,
    AlertLevel.MANAGER_APPROVAL: 1,
    AlertLevel.STRATEGIC_CONFIRM: 2,
    AlertLevel.EXECUTIVE_APPROVAL: 3,
}

LEVEL_LABEL = {
    AlertLevel.INFO: "提示",
    AlertLevel.MANAGER_APPROVAL: "需审批",
    AlertLevel.STRATEGIC_CONFIRM: "强预警",
    AlertLevel.EXECUTIVE_APPROVAL: "高层审批",
}


class StrategicReason(str, Enum):
    VOLUME_FOR_PRICE = "以量换价"
    STRATEGIC_ACCOUNT = "战略客户维护"
    WIN_FROM_COMPETITOR = "抢占竞品份额"
    CLEAR_STALE_STOCK = "清理呆滞库存"
    MONTHLY_TARGET = "冲月度任务"
    ANNUAL_CONTRACT = "锁定年度协议"


@dataclass
class Alert:
    level: AlertLevel
    code: str
    message: str

    def __str__(self) -> str:
        return f"[{LEVEL_LABEL[self.level]}] {self.message}"


@dataclass
class VolumeBreakEven:
    """以量换价盈亏平衡结果。"""

    loss_per_ton: float
    total_loss: float
    recovery_margin_per_ton: float
    breakeven_extra_tons: float
    customer_tons_6m: float
    feasible_by_history: bool

    def describe(self) -> str:
        verdict = "按客户历史采购量可覆盖" if self.feasible_by_history else "按客户历史采购量，以量换价不成立"
        return (
            f"本单让利 {self.total_loss:,.0f} 元，按后续 {self.recovery_margin_per_ton:.0f} 元/吨毛利"
            f"需追加 {self.breakeven_extra_tons:,.0f} 吨方可打平；"
            f"客户近 6 个月累计采购 {self.customer_tons_6m:,.0f} 吨，{verdict}。"
        )


@dataclass
class QuoteAssessment:
    proposed_price: float
    option: QuoteOption
    alerts: list[Alert] = field(default_factory=list)
    break_even: Optional[VolumeBreakEven] = None
    expected_counter_offer: Optional[float] = None
    customer_expected_price: Optional[float] = None

    @property
    def highest_level(self) -> AlertLevel:
        if not self.alerts:
            return AlertLevel.INFO
        return max((a.level for a in self.alerts), key=LEVEL_ORDER.get)

    @property
    def requires_strategic_reason(self) -> bool:
        return LEVEL_ORDER[self.highest_level] >= LEVEL_ORDER[AlertLevel.STRATEGIC_CONFIRM]

    @property
    def requires_compensation_plan(self) -> bool:
        return self.highest_level == AlertLevel.EXECUTIVE_APPROVAL

    @property
    def can_submit_without_approval(self) -> bool:
        return self.highest_level == AlertLevel.INFO


def volume_break_even(
    loss_per_ton: float,
    tons: float,
    recovery_margin_per_ton: float,
    stats: Optional[CustomerProductStats],
) -> VolumeBreakEven:
    total_loss = round(loss_per_ton * tons, 2)
    extra_tons = total_loss / recovery_margin_per_ton if recovery_margin_per_ton > 0 else float("inf")
    customer_tons = stats.total_tons_6m if stats else 0.0
    return VolumeBreakEven(
        loss_per_ton=round(loss_per_ton, 2),
        total_loss=total_loss,
        recovery_margin_per_ton=recovery_margin_per_ton,
        breakeven_extra_tons=round(extra_tons, 1),
        customer_tons_6m=customer_tons,
        feasible_by_history=customer_tons >= extra_tons,
    )


def _cost_line_alerts(
    proposed: float,
    option: QuoteOption,
    tons: float,
    policy: PricingPolicy,
    market: MarketPrice,
    stats: Optional[CustomerProductStats],
) -> tuple[list[Alert], Optional[VolumeBreakEven]]:
    lines = option.cost_lines
    alerts: list[Alert] = []
    break_even: Optional[VolumeBreakEven] = None
    margin = round(proposed - lines.full_cost, 2)

    if proposed >= lines.target_line:
        pass
    elif proposed >= lines.floor_line:
        alerts.append(
            Alert(
                AlertLevel.INFO,
                "BELOW_TARGET_MARGIN",
                f"本次报价毛利 {margin:.0f} 元/吨，低于目标毛利 {policy.target_margin:.0f}，仍在授权范围内。",
            )
        )
    elif proposed >= lines.full_cost:
        gap = round(lines.floor_line - proposed, 2)
        alerts.append(
            Alert(
                AlertLevel.MANAGER_APPROVAL,
                "BELOW_FLOOR_MARGIN",
                f"本次报价低于毛利底线 {gap:.0f} 元/吨（毛利仅 {margin:.0f} 元/吨），需要销售经理审批并填写理由。",
            )
        )
    else:
        loss_per_ton = round(lines.full_cost - proposed, 2)
        loss_pct = loss_per_ton / lines.full_cost
        total_loss = round(loss_per_ton * tons, 2)
        break_even = volume_break_even(loss_per_ton, tons, policy.floor_margin, stats)
        if loss_pct < policy.below_cost_escalation_pct:
            alerts.append(
                Alert(
                    AlertLevel.STRATEGIC_CONFIRM,
                    "BELOW_FULL_COST",
                    f"此报价低于完全成本线 {loss_pct:.1%}（亏损约 {loss_per_ton:.0f} 元/吨，本单预计亏损 {total_loss:,.0f} 元），"
                    f"建议确认是否有以量换价的战略考量。{break_even.describe()}",
                )
            )
        else:
            alerts.append(
                Alert(
                    AlertLevel.EXECUTIVE_APPROVAL,
                    "BELOW_FULL_COST_ESCALATED",
                    f"此报价低于成本线 {loss_pct:.1%}，本单预计亏损 {total_loss:,.0f} 元。"
                    f"请确认是否有以量换价的战略考量，并说明补偿来源（年度总量承诺 / 搭售高毛利品种 / 改现款 / 后返）。"
                    f"{break_even.describe()}",
                )
            )

    if market.trend_7d > 0 and proposed < lines.replacement_cost:
        gap = round(lines.replacement_cost - proposed, 2)
        alerts.append(
            Alert(
                AlertLevel.MANAGER_APPROVAL,
                "BELOW_REPLACEMENT_COST",
                f"市场处于涨势，报价低于当前重置成本 {gap:.0f} 元/吨，卖出后补货将亏损，建议缩短有效期或提高报价。",
            )
        )
    return alerts, break_even


def _customer_history_alerts(
    proposed_ex_warehouse_cash: float,
    market: MarketPrice,
    stats: Optional[CustomerProductStats],
    policy: PricingPolicy,
) -> tuple[list[Alert], Optional[float], Optional[float]]:
    alerts: list[Alert] = []
    if stats is None or stats.is_dormant:
        alerts.append(
            Alert(
                AlertLevel.INFO,
                "DORMANT_OR_NEW_CUSTOMER",
                "客户近 6 个月无成交记录，按新客户/争取回归策略处理：建议现款、报价有效期缩短。",
            )
        )
        return alerts, None, None

    expected_price = None
    if stats.avg_basis_6m is not None:
        expected_price = round(market.price_today + stats.avg_basis_6m, 2)
        proposed_basis = round(proposed_ex_warehouse_cash - market.price_today, 2)
        deviation = round(proposed_basis - stats.avg_basis_6m, 2)
        if deviation > policy.customer_basis_alert:
            alerts.append(
                Alert(
                    AlertLevel.INFO,
                    "ABOVE_CUSTOMER_HABIT",
                    f"本次基差 {proposed_basis:+.0f} 高于客户 6 个月平均基差 {stats.avg_basis_6m:+.0f} 达 {deviation:.0f} 元/吨，"
                    f"高于客户历史习惯价（心理预期约 {expected_price:,.0f}），成交概率下降。",
                )
            )
        elif deviation < -policy.customer_basis_alert:
            alerts.append(
                Alert(
                    AlertLevel.INFO,
                    "BELOW_CUSTOMER_HABIT",
                    f"本次基差 {proposed_basis:+.0f} 低于客户 6 个月平均基差 {stats.avg_basis_6m:+.0f} 达 {-deviation:.0f} 元/吨，"
                    f"存在让利过多的可能，请确认是否必要。",
                )
            )

    counter_offer = None
    if stats.avg_counter_offer_pct:
        counter_offer = round(proposed_ex_warehouse_cash * (1 - stats.avg_counter_offer_pct), 2)
    return alerts, expected_price, counter_offer


def _market_alerts(
    proposed_ex_warehouse_cash: float,
    delivered_price: float,
    option: QuoteOption,
    customer: Customer,
    market: MarketPrice,
    policy: PricingPolicy,
) -> list[Alert]:
    alerts: list[Alert] = []
    deviation = (proposed_ex_warehouse_cash - market.price_today) / market.price_today
    if abs(deviation) > policy.market_deviation_alert_pct:
        direction = "高于" if deviation > 0 else "低于"
        alerts.append(
            Alert(
                AlertLevel.INFO,
                "MARKET_DEVIATION",
                f"自提现款口径报价 {direction}同规格市场价 {abs(deviation):.1%}（市场价 {market.price_today:,.0f}）。",
            )
        )

    if market.internal_avg_deal_30d:
        internal_dev = (proposed_ex_warehouse_cash - market.internal_avg_deal_30d) / market.internal_avg_deal_30d
        if internal_dev < -policy.internal_consistency_alert_pct:
            alerts.append(
                Alert(
                    AlertLevel.INFO,
                    "BELOW_INTERNAL_AVG",
                    f"低于公司近 30 天同品对其他客户成交均价 {market.internal_avg_deal_30d:,.0f} 达 {-internal_dev:.1%}，"
                    f"注意价格体系一致性。",
                )
            )

    if market.substitute_group_avg and market.substitute_group_avg < market.price_today:
        alerts.append(
            Alert(
                AlertLevel.INFO,
                "SUBSTITUTE_AVAILABLE",
                f"同类可替代产品均价 {market.substitute_group_avg:,.0f}，比指定规格低 "
                f"{market.price_today - market.substitute_group_avg:.0f} 元/吨，客户未指定品牌时可给替代方案。",
            )
        )

    competitor = local_competitor_price(customer)
    if competitor is not None:
        gap = round(delivered_price - competitor, 2)
        if gap > 0:
            alerts.append(
                Alert(
                    AlertLevel.INFO,
                    "LOCAL_COMPETITOR",
                    f"送到价高于客户当地市场价+短途运费（{competitor:,.0f}）{gap:.0f} 元/吨，竞争力不足。",
                )
            )
    return alerts


def assess_quote(
    proposed_price: float,
    option: QuoteOption,
    tons: float,
    customer: Customer,
    market: MarketPrice,
    policy: PricingPolicy,
    stats: Optional[CustomerProductStats] = None,
) -> QuoteAssessment:
    """对拟报价（与 option 相同的交货/付款口径）进行全面校验。"""
    b = option.breakdown
    # 折算成"现款自提"口径，与市场价、客户历史基差同口径比较
    ex_wh_cash = round(proposed_price - b.freight - b.special_handling - b.finance_cost, 2)

    cost_alerts, break_even = _cost_line_alerts(proposed_price, option, tons, policy, market, stats)
    hist_alerts, expected_price, counter_offer = _customer_history_alerts(ex_wh_cash, market, stats, policy)
    mkt_alerts = _market_alerts(ex_wh_cash, proposed_price, option, customer, market, policy)

    return QuoteAssessment(
        proposed_price=proposed_price,
        option=option,
        alerts=cost_alerts + hist_alerts + mkt_alerts,
        break_even=break_even,
        expected_counter_offer=counter_offer,
        customer_expected_price=expected_price,
    )
