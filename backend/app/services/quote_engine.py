"""智能报价引擎 - 库存匹配、价格计算与推荐"""

import logging
from typing import Optional
from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.category import Inventory, Customer
from app.schemas.quote import InquiryItem, QuoteOption, QuoteResult
from app.core.config import settings

logger = logging.getLogger(__name__)


class QuoteEngine:

    async def match_and_quote(
        self,
        db: AsyncSession,
        item: InquiryItem,
        customer: Optional[Customer] = None,
    ) -> QuoteResult:
        """根据询价项匹配库存并生成报价方案（最多3个选项）"""

        exact_matches = await self._find_exact_matches(db, item)
        similar_matches = await self._find_similar_matches(db, item)

        all_candidates = exact_matches + [m for m in similar_matches if m.id not in {e.id for e in exact_matches}]

        if not all_candidates:
            return QuoteResult(
                inquiry_item=item,
                options=[],
                message=f"抱歉，暂未找到匹配的 {item.category} {item.spec or ''} 库存。",
            )

        margin = self._get_margin(customer)
        options = []
        labels = ["A", "B", "C"]

        for i, inv in enumerate(all_candidates[:settings.RECOMMENDATION_COUNT]):
            is_exact = inv in exact_matches
            price = self._calculate_price(inv, customer, item.quantity or 1, is_exact)
            qty = item.quantity or 1.0

            option = QuoteOption(
                option_label=labels[i] if i < len(labels) else str(i + 1),
                inventory_id=inv.id,
                category_name=inv.category_name,
                spec=inv.spec,
                material=inv.material,
                origin=inv.origin,
                tolerance=inv.tolerance,
                stock_quantity=inv.stock_quantity,
                unit_price=price,
                quantity=qty,
                total_amount=round(price * qty, 2),
                is_exact_match=is_exact,
                match_score=self._calc_match_score(inv, item),
                remark=self._build_remark(inv, is_exact),
            )
            options.append(option)

        message = self._build_quote_message(item, options)
        return QuoteResult(inquiry_item=item, options=options, message=message)

    async def _find_exact_matches(self, db: AsyncSession, item: InquiryItem) -> list[Inventory]:
        conditions = [Inventory.is_available == True]

        if item.category:
            conditions.append(Inventory.category_name == item.category)
        if item.spec:
            conditions.append(Inventory.spec == item.spec)
        if item.material:
            conditions.append(Inventory.material == item.material)
        if item.origin:
            conditions.append(Inventory.origin == item.origin)

        stmt = select(Inventory).where(and_(*conditions)).order_by(Inventory.sale_price.asc()).limit(5)
        result = await db.execute(stmt)
        return list(result.scalars().all())

    async def _find_similar_matches(self, db: AsyncSession, item: InquiryItem) -> list[Inventory]:
        """模糊匹配 - 同品类、相似规格的替代方案"""
        conditions = [Inventory.is_available == True]

        if item.category:
            conditions.append(Inventory.category_name == item.category)

        stmt = select(Inventory).where(and_(*conditions)).order_by(Inventory.sale_price.asc()).limit(20)
        result = await db.execute(stmt)
        candidates = list(result.scalars().all())

        scored = []
        for inv in candidates:
            score = self._calc_match_score(inv, item)
            if score > 0.3:
                scored.append((score, inv))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [inv for _, inv in scored[:10]]

    def _calc_match_score(self, inv: Inventory, item: InquiryItem) -> float:
        score = 0.0
        total_weight = 0.0

        if item.spec:
            total_weight += 0.4
            if inv.spec == item.spec:
                score += 0.4
            elif item.spec.lower() in inv.spec.lower() or inv.spec.lower() in item.spec.lower():
                score += 0.2

        if item.material:
            total_weight += 0.25
            if inv.material == item.material:
                score += 0.25
            elif item.material.upper() in inv.material.upper():
                score += 0.1

        if item.origin:
            total_weight += 0.2
            if inv.origin == item.origin:
                score += 0.2

        if item.tolerance:
            total_weight += 0.15
            if inv.tolerance == item.tolerance:
                score += 0.15

        if total_weight == 0:
            return 0.5
        return round(score / max(total_weight, 1.0), 2)

    def _get_margin(self, customer: Optional[Customer]) -> float:
        if customer is None:
            return settings.PROFIT_CUSTOMER_MARGIN
        if customer.customer_type == "price_sensitive":
            return settings.PRICE_SENSITIVE_MARGIN
        if customer.customer_type == "profit":
            return settings.PROFIT_CUSTOMER_MARGIN
        return (settings.PROFIT_CUSTOMER_MARGIN + settings.PRICE_SENSITIVE_MARGIN) / 2

    def _calculate_price(
        self,
        inv: Inventory,
        customer: Optional[Customer],
        quantity: float,
        is_exact: bool,
    ) -> float:
        """根据客户类型、采购量、是否精确匹配计算报价"""
        base_price = inv.sale_price
        margin = self._get_margin(customer)

        volume_discount = 0.0
        if quantity >= 100:
            volume_discount = 0.02
        elif quantity >= 50:
            volume_discount = 0.01
        elif quantity >= 20:
            volume_discount = 0.005

        if not is_exact:
            margin *= 0.8

        final_price = base_price * (1 + margin - volume_discount)
        final_price = max(final_price, inv.min_sale_price)

        return round(final_price, 2)

    def _build_remark(self, inv: Inventory, is_exact: bool) -> str:
        parts = []
        if not is_exact:
            parts.append("替代推荐")
        if inv.stock_quantity < 10:
            parts.append(f"库存紧张，仅剩{inv.stock_quantity}吨")
        if inv.remark:
            parts.append(inv.remark)
        return "；".join(parts)

    def _build_quote_message(self, item: InquiryItem, options: list[QuoteOption]) -> str:
        lines = [f"📋 **{item.category or '商品'} {item.spec or ''} 报价方案**\n"]

        for opt in options:
            tag = "✅ 精确匹配" if opt.is_exact_match else "💡 替代推荐"
            lines.append(f"**方案{opt.option_label}** ({tag})")
            lines.append(f"  品名：{opt.category_name} {opt.spec}")
            if opt.material:
                lines.append(f"  材质：{opt.material}")
            if opt.origin:
                lines.append(f"  产地：{opt.origin}")
            if opt.tolerance:
                lines.append(f"  负差：{opt.tolerance}")
            lines.append(f"  单价：¥{opt.unit_price}/吨")
            lines.append(f"  数量：{opt.quantity}吨")
            lines.append(f"  金额：¥{opt.total_amount}")
            if opt.stock_quantity > 0:
                lines.append(f"  库存：{opt.stock_quantity}吨")
            if opt.remark:
                lines.append(f"  备注：{opt.remark}")
            lines.append("")

        lines.append("请回复方案编号（如 A）选择，或直接报出您的期望价格进行议价。")
        return "\n".join(lines)

    async def adjust_price(
        self,
        option: QuoteOption,
        target_price: float,
        inv: Inventory,
        customer: Optional[Customer],
        negotiation_round: int,
    ) -> tuple[bool, float, str]:
        """还价处理，返回 (是否接受, 调整后价格, 回复消息)"""
        floor_price = inv.min_sale_price

        if target_price >= option.unit_price:
            return True, option.unit_price, "好的，价格确认！"

        if target_price < floor_price:
            gap = floor_price - target_price
            return False, option.unit_price, (
                f"抱歉，您的报价与我们的成本差距较大（差 ¥{gap:.0f}/吨），"
                f"目前最优价格为 ¥{option.unit_price}/吨，请您再考虑下。"
            )

        max_discount = settings.MAX_NEGOTIATION_DISCOUNT
        step_ratio = max_discount / max(3, option.quantity / 20)
        new_price = option.unit_price - (step_ratio * option.unit_price * min(negotiation_round, 3))
        new_price = max(new_price, floor_price)

        if target_price >= new_price:
            return True, target_price, f"好的，¥{target_price}/吨 可以成交！"

        return False, round(new_price, 2), (
            f"您的报价 ¥{target_price}/吨 稍低了些，我们可以给到 ¥{new_price:.0f}/吨，"
            f"这已经是非常优惠的价格了。您看可以吗？"
        )


quote_engine = QuoteEngine()
