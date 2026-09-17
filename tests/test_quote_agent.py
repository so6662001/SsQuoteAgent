import unittest
from datetime import date

from quote_agent.alerts import AlertLevel, assess_quote, volume_break_even
from quote_agent.demo import sample_data
from quote_agent.models import CustomerProductStats, FreightRate, PaymentTerm, PricingPolicy
from quote_agent.pricing import build_options, finance_cost_per_ton


class PricingTests(unittest.TestCase):
    def setUp(self):
        (
            self.request,
            self.warehouses,
            self.lots,
            self.freight_rates,
            self.market,
            self.stats,
            self.policy,
        ) = sample_data()
        self.options = build_options(
            self.request, self.warehouses, self.lots, self.freight_rates, self.market, self.policy
        )
        self.best = self.options[0]

    def test_breakdown_sums_to_full_cost_and_price(self):
        b = self.best.breakdown
        self.assertAlmostEqual(b.full_cost, 3720 + 15 + 45 + b.finance_cost, places=2)
        self.assertAlmostEqual(
            b.suggested_price,
            b.full_cost + b.risk_premium + b.target_margin - b.volume_discount + b.retail_surcharge,
            places=2,
        )
        self.assertAlmostEqual(self.best.ex_warehouse_price, self.best.delivered_price - 45, places=2)

    def test_options_sorted_by_delivered_price(self):
        prices = [o.delivered_price for o in self.options]
        self.assertEqual(prices, sorted(prices))
        self.assertEqual(self.best.warehouse.warehouse_id, "WH-SH")

    def test_cost_lines_are_consistent(self):
        lines = self.best.cost_lines
        self.assertAlmostEqual(lines.floor_line, lines.full_cost + self.policy.floor_margin, places=2)
        self.assertAlmostEqual(lines.target_line, lines.full_cost + self.policy.target_margin, places=2)
        # 涨势中重置成本（按市场价 3800 进货）高于实际库存成本 3720
        self.assertAlmostEqual(lines.replacement_cost - lines.full_cost, 80, places=2)

    def test_small_order_pays_truckload_minimum(self):
        rate = FreightRate("WH", "X", distance_km=100, rate_per_ton=45.0, min_charge_per_trip=1200.0)
        self.assertEqual(rate.freight_per_ton(40), 45.0)
        self.assertEqual(rate.freight_per_ton(10), 120.0)

    def test_finance_cost(self):
        policy = PricingPolicy(target_margin=80, floor_margin=40, monthly_interest_rate=0.01)
        self.assertEqual(finance_cost_per_ton(3000, PaymentTerm.CASH, policy), 0)
        self.assertEqual(finance_cost_per_ton(3000, PaymentTerm.NET_60, policy), 60)

    def test_stale_lot_is_flagged(self):
        nanjing = next(o for o in self.options if o.warehouse.warehouse_id == "WH-NJ")
        self.assertTrue(any("呆滞" in n for n in nanjing.notes))

    def test_competitiveness_gap(self):
        gap = self.best.competitiveness_gap(self.request.customer)
        self.assertAlmostEqual(gap, self.best.delivered_price - 3850, places=2)


class AlertTests(unittest.TestCase):
    def setUp(self):
        (
            self.request,
            self.warehouses,
            self.lots,
            self.freight_rates,
            self.market,
            self.stats,
            self.policy,
        ) = sample_data()
        self.best = build_options(
            self.request, self.warehouses, self.lots, self.freight_rates, self.market, self.policy
        )[0]

    def assess(self, price, stats="default"):
        return assess_quote(
            price,
            self.best,
            self.request.tons,
            self.request.customer,
            self.market,
            self.policy,
            self.stats if stats == "default" else stats,
        )

    def codes(self, assessment):
        return {a.code for a in assessment.alerts}

    def test_suggested_price_has_no_approval_requirement(self):
        a = self.assess(self.best.delivered_price)
        self.assertEqual(a.highest_level, AlertLevel.INFO)
        self.assertTrue(a.can_submit_without_approval)
        self.assertNotIn("BELOW_TARGET_MARGIN", self.codes(a))

    def test_between_floor_and_target_is_info(self):
        a = self.assess(self.best.cost_lines.floor_line + 5)
        self.assertIn("BELOW_TARGET_MARGIN", self.codes(a))
        self.assertEqual(a.highest_level, AlertLevel.MANAGER_APPROVAL)  # 涨势中低于重置成本
        self.assertIn("BELOW_REPLACEMENT_COST", self.codes(a))

    def test_below_floor_requires_manager(self):
        a = self.assess(self.best.cost_lines.full_cost + 10)
        self.assertIn("BELOW_FLOOR_MARGIN", self.codes(a))
        self.assertEqual(a.highest_level, AlertLevel.MANAGER_APPROVAL)
        self.assertFalse(a.requires_strategic_reason)

    def test_below_cost_under_5pct_asks_for_strategic_reason(self):
        price = round(self.best.cost_lines.full_cost * 0.985, 2)
        a = self.assess(price)
        alert = next(x for x in a.alerts if x.code == "BELOW_FULL_COST")
        self.assertEqual(alert.level, AlertLevel.STRATEGIC_CONFIRM)
        self.assertIn("建议确认是否有以量换价的战略考量", alert.message)
        self.assertTrue(a.requires_strategic_reason)
        self.assertFalse(a.requires_compensation_plan)
        self.assertIsNotNone(a.break_even)

    def test_below_cost_over_5pct_escalates_to_executive(self):
        price = round(self.best.cost_lines.full_cost * 0.94, 2)
        a = self.assess(price)
        self.assertIn("BELOW_FULL_COST_ESCALATED", self.codes(a))
        self.assertEqual(a.highest_level, AlertLevel.EXECUTIVE_APPROVAL)
        self.assertTrue(a.requires_compensation_plan)

    def test_escalation_threshold_is_configurable(self):
        self.policy.below_cost_escalation_pct = 0.10
        price = round(self.best.cost_lines.full_cost * 0.94, 2)
        a = self.assess(price)
        self.assertIn("BELOW_FULL_COST", self.codes(a))
        self.assertNotIn("BELOW_FULL_COST_ESCALATED", self.codes(a))

    def test_volume_break_even_against_customer_history(self):
        small_history = CustomerProductStats("c", "f", deal_count_6m=2, total_tons_6m=50.0)
        be = volume_break_even(loss_per_ton=58, tons=50, recovery_margin_per_ton=40, stats=small_history)
        self.assertEqual(be.total_loss, 2900)
        self.assertEqual(be.breakeven_extra_tons, 72.5)
        self.assertFalse(be.feasible_by_history)
        self.assertIn("以量换价不成立", be.describe())

    def test_customer_habit_comparison_uses_basis(self):
        # 客户平均基差 +45，报一个基差 +100 的价：自提现款价 = 3900
        b = self.best.breakdown
        price = 3900 + b.freight + b.special_handling + b.finance_cost
        a = self.assess(price)
        self.assertIn("ABOVE_CUSTOMER_HABIT", self.codes(a))
        self.assertAlmostEqual(a.customer_expected_price, 3845, places=2)
        self.assertAlmostEqual(a.expected_counter_offer, 3900 * (1 - 0.012), places=2)

    def test_dormant_customer_flagged(self):
        dormant = CustomerProductStats("c", "f")
        a = self.assess(self.best.delivered_price, stats=dormant)
        self.assertIn("DORMANT_OR_NEW_CUSTOMER", self.codes(a))
        a_none = self.assess(self.best.delivered_price, stats=None)
        self.assertIn("DORMANT_OR_NEW_CUSTOMER", self.codes(a_none))

    def test_market_and_internal_consistency_alerts(self):
        a = self.assess(self.best.cost_lines.full_cost + 10)
        self.assertIn("BELOW_INTERNAL_AVG", self.codes(a))
        self.assertIn("LOCAL_COMPETITOR", self.codes(self.assess(self.best.delivered_price)))
        self.assertIn("SUBSTITUTE_AVAILABLE", self.codes(a))


if __name__ == "__main__":
    unittest.main()
