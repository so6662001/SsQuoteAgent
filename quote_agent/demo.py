"""可运行示例：苏州某机械厂采购 Q235B 热卷 50 吨，送到、月结 30 天。

运行：python -m quote_agent.demo
"""

from __future__ import annotations

from datetime import date

from .alerts import LEVEL_LABEL, assess_quote
from .models import (
    Customer,
    CustomerProductStats,
    CustomerTier,
    DeliveryTerm,
    FreightRate,
    InventoryLot,
    MarketPrice,
    PaymentTerm,
    PricingPolicy,
    Product,
    QuoteRequest,
    Warehouse,
)
from .pricing import build_options, local_competitor_price, quote_validity_days

TODAY = date(2026, 9, 17)

PAYMENT_LABEL = {
    PaymentTerm.CASH: "现款现货",
    PaymentTerm.NET_30: "月结 30 天",
    PaymentTerm.NET_60: "月结 60 天",
    PaymentTerm.NET_90: "月结 90 天",
    PaymentTerm.BANK_ACCEPTANCE: "承兑汇票",
}


def sample_data():
    product = Product(
        product_id="HRC-Q235B-3.0x1500",
        category="热轧卷板",
        grade="Q235B",
        spec="3.0*1500*C",
        brand="沙钢",
        family_id="HRC-Q235B",
    )
    warehouses = [
        Warehouse("WH-SH", "上海宝山仓", "上海", outbound_fee=15.0),
        Warehouse("WH-NJ", "南京江宁仓", "南京", outbound_fee=12.0),
    ]
    lots = [
        InventoryLot("LOT-SH-01", "WH-SH", product.product_id, unit_cost=3720.0, available_tons=120.0, received_on=date(2026, 8, 28)),
        InventoryLot("LOT-NJ-01", "WH-NJ", product.product_id, unit_cost=3700.0, available_tons=80.0, received_on=date(2026, 8, 3)),
    ]
    freight_rates = [
        FreightRate("WH-SH", "苏州", distance_km=100, rate_per_ton=45.0, min_charge_per_trip=1200.0),
        FreightRate("WH-NJ", "苏州", distance_km=220, rate_per_ton=75.0, min_charge_per_trip=2000.0),
    ]
    market = MarketPrice(
        product_id=product.product_id,
        city="上海",
        as_of=TODAY,
        price_today=3800.0,
        price_7d_avg=3770.0,
        price_30d_avg=3740.0,
        trend_7d=60.0,
        volatility_30d=25.0,
        substitute_group_avg=3720.0,
        internal_avg_deal_30d=3855.0,
        internal_deal_tons_30d=860.0,
    )
    customer = Customer(
        customer_id="C-SZ-001",
        name="苏州某机械制造有限公司",
        city="苏州",
        tier=CustomerTier.REGULAR,
        industry="机械制造",
        credit_score=82,
        default_payment_term=PaymentTerm.NET_30,
        local_market_price=3820.0,
        local_short_haul_freight=30.0,
    )
    stats = CustomerProductStats(
        customer_id=customer.customer_id,
        family_id=product.family_id,
        avg_price_6m=3712.0,
        avg_basis_6m=45.0,
        min_basis_6m=20.0,
        max_basis_6m=70.0,
        deal_count_6m=6,
        total_tons_6m=320.0,
        last_deal_price=3760.0,
        last_deal_date=date(2026, 7, 22),
        last_deal_basis=45.0,
        quote_to_deal_ratio_6m=0.55,
        avg_counter_offer_pct=0.012,
    )
    policy = PricingPolicy(target_margin=80.0, floor_margin=40.0)
    request = QuoteRequest(
        customer=customer,
        product=product,
        tons=50.0,
        delivery_term=DeliveryTerm.DELIVERED,
        payment_term=PaymentTerm.NET_30,
        quote_date=TODAY,
    )
    return request, warehouses, lots, freight_rates, market, stats, policy


def print_assessment(title: str, assessment) -> None:
    print(f"\n>>> {title}：拟报价 {assessment.proposed_price:,.0f} 元/吨")
    print(f"    最高预警级别：{LEVEL_LABEL[assessment.highest_level]}")
    if assessment.requires_strategic_reason:
        print("    需选择战略理由：以量换价 / 战略客户维护 / 抢占竞品份额 / 清理呆滞库存 / 冲月度任务 / 锁定年度协议")
    if assessment.requires_compensation_plan:
        print("    需填写补偿方案并提交总经理审批")
    for alert in assessment.alerts:
        print(f"    {alert}")
    if assessment.expected_counter_offer:
        print(f"    预计客户还价至约 {assessment.expected_counter_offer:,.0f}（自提现款口径）")


def main() -> None:
    request, warehouses, lots, freight_rates, market, stats, policy = sample_data()
    options = build_options(request, warehouses, lots, freight_rates, market, policy)
    customer = request.customer

    print(f"报价：{request.product.display_name}，{request.tons:.0f} 吨，送到{customer.city}，{PAYMENT_LABEL[request.payment_term]}")
    print(f"报价有效期：{quote_validity_days(market, policy)} 天（近 7 天涨 {market.trend_7d:.0f} 元，波动 {market.volatility_30d:.0f} 元/日）")

    for idx, opt in enumerate(options, 1):
        print(f"\n方案 {idx}：{opt.warehouse.name} 发货（{opt.distance_km:.0f} km，库龄 {opt.lot_age_days} 天）")
        for name, value in opt.breakdown.as_rows():
            if value:
                print(f"    {name:<6}{value:>10,.2f}")
        print(f"    {'完全成本':<6}{opt.cost_lines.full_cost:>10,.2f}")
        print(f"    {'建议送到价':<5}{opt.delivered_price:>10,.2f}    自提价 {opt.ex_warehouse_price:,.2f}")
        gap = opt.competitiveness_gap(customer)
        if gap is not None:
            verdict = "偏贵" if gap > 0 else "有优势"
            print(f"    对比客户当地市场价+短途运费 {local_competitor_price(customer):,.0f}：{gap:+.0f} 元/吨，{verdict}")
        for note in opt.notes:
            print(f"    注：{note}")

    best = options[0]
    print("\n价格对比（自提现款口径）：")
    print(f"    同规格市场价          {market.price_today:>8,.0f}")
    print(f"    同类替代品均价        {market.substitute_group_avg:>8,.0f}")
    print(f"    内部近 30 天成交均价  {market.internal_avg_deal_30d:>8,.0f}")
    print(f"    客户 6 个月均价       {stats.avg_price_6m:>8,.0f}（平均基差 {stats.avg_basis_6m:+.0f}，心理预期约 {market.price_today + stats.avg_basis_6m:,.0f}）")
    print(f"    客户上次成交价        {stats.last_deal_price:>8,.0f}（{stats.last_deal_date}，基差 {stats.last_deal_basis:+.0f}）")

    print_assessment("场景 A：按系统建议价报价", assess_quote(best.delivered_price, best, request.tons, customer, market, policy, stats))
    print_assessment("场景 B：业务员为争取成交压到毛利底线以下", assess_quote(best.cost_lines.full_cost + 20, best, request.tons, customer, market, policy, stats))
    print_assessment("场景 C：业务员报价低于完全成本约 1.5%", assess_quote(round(best.cost_lines.full_cost * 0.985, 0), best, request.tons, customer, market, policy, stats))
    print_assessment("场景 D：业务员报价低于完全成本超过 5%", assess_quote(round(best.cost_lines.full_cost * 0.94, 0), best, request.tons, customer, market, policy, stats))


if __name__ == "__main__":
    main()
