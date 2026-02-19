"""
智能定价引擎
根据客户类型、采购量、库存情况等因素生成最优报价方案
"""
from typing import List, Optional, Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from loguru import logger

from app.models.models import Inventory, Customer, CustomerType
from app.schemas.schemas import InquiryItem, QuoteItem, QuoteOption
from app.services.inventory_matcher import (
    find_matching_inventory, find_similar_inventory,
    calculate_weight_from_quantity, check_stock_availability,
)
from app.core.config import settings


async def generate_quote_options(
    db: AsyncSession,
    items: List[InquiryItem],
    customer_id: Optional[int] = None,
) -> List[QuoteOption]:
    """
    生成3种报价方案：
    方案一：精确匹配 - 完全符合客户要求的最优报价
    方案二：性价比方案 - 可能替换产地/批次获得更优价格
    方案三：推荐方案 - 基于相似商品的替代方案
    """
    customer = None
    if customer_id:
        result = await db.execute(select(Customer).where(Customer.id == customer_id))
        customer = result.scalar_one_or_none()

    pricing_factor = _get_pricing_factor(customer)

    option1_items = []
    option2_items = []
    option3_items = []
    used_inv_ids = []

    for item in items:
        matches = await find_matching_inventory(db, item)
        if not matches:
            continue

        weight = item.weight or 0
        if not weight and item.quantity and matches:
            weight = calculate_weight_from_quantity(matches[0], item.quantity)
        if not weight:
            weight = 1.0

        # 方案一：精确匹配，取最优价
        best = matches[0]
        price1 = _calculate_price(best, weight, pricing_factor, "exact")
        option1_items.append(_build_quote_item(best, item, price1, weight))
        used_inv_ids.append(best.id)

        # 方案二：性价比方案 - 找价格最低的匹配项
        cheapest = min(matches, key=lambda x: x.sale_price)
        if cheapest.id != best.id:
            price2 = _calculate_price(cheapest, weight, pricing_factor, "value")
            option2_items.append(_build_quote_item(cheapest, item, price2, weight))
        else:
            similar = await find_similar_inventory(db, item, exclude_ids=[best.id])
            if similar:
                alt = min(similar, key=lambda x: x.sale_price)
                price2 = _calculate_price(alt, weight, pricing_factor, "value")
                qi = _build_quote_item(alt, item, price2, weight)
                qi.remark = f"替代产地：{alt.origin or '其他'}"
                option2_items.append(qi)
            else:
                price2 = _calculate_price(best, weight, pricing_factor, "value")
                option2_items.append(_build_quote_item(best, item, price2, weight))

        # 方案三：推荐方案 - 相似商品替代
        similar_all = await find_similar_inventory(db, item, exclude_ids=used_inv_ids, limit=3)
        if similar_all:
            alt = similar_all[0]
            price3 = _calculate_price(alt, weight, pricing_factor, "recommend")
            qi = _build_quote_item(alt, item, price3, weight)
            qi.remark = _build_recommendation_remark(alt, best)
            option3_items.append(qi)
        else:
            price3 = _calculate_price(best, weight, pricing_factor, "recommend")
            q3 = _build_quote_item(best, item, price3, weight)
            q3.remark = "与方案一相同"
            option3_items.append(q3)

    options = []

    if option1_items:
        options.append(QuoteOption(
            option_id=1,
            option_name="精确匹配方案",
            option_desc="完全匹配您的要求，价格为当前最优报价",
            items=option1_items,
            total_amount=sum(i.total_price for i in option1_items),
            total_weight=sum(i.weight or 0 for i in option1_items),
            is_recommended=True,
        ))

    if option2_items:
        options.append(QuoteOption(
            option_id=2,
            option_name="性价比方案",
            option_desc="可能替换产地/批次，为您争取更低价格",
            items=option2_items,
            total_amount=sum(i.total_price for i in option2_items),
            total_weight=sum(i.weight or 0 for i in option2_items),
            is_recommended=False,
        ))

    if option3_items:
        options.append(QuoteOption(
            option_id=3,
            option_name="推荐替代方案",
            option_desc="相似规格商品推荐，库存充足价格合理",
            items=option3_items,
            total_amount=sum(i.total_price for i in option3_items),
            total_weight=sum(i.weight or 0 for i in option3_items),
            is_recommended=False,
        ))

    return options


def _get_pricing_factor(customer: Optional[Customer]) -> Dict[str, float]:
    """根据客户画像获取定价因子"""
    if not customer:
        return {
            "base_discount": 0.0,
            "volume_discount": 0.01,
            "loyalty_discount": 0.0,
            "margin_floor": settings.DEFAULT_PROFIT_MARGIN,
        }

    base_discount = 0.0
    volume_discount = 0.01
    loyalty_discount = 0.0

    if customer.customer_type == CustomerType.PRICE_SENSITIVE:
        base_discount = 0.02
        margin_floor = settings.MIN_PROFIT_MARGIN
    elif customer.customer_type == CustomerType.PROFIT:
        base_discount = 0.0
        margin_floor = settings.DEFAULT_PROFIT_MARGIN
    else:
        margin_floor = settings.DEFAULT_PROFIT_MARGIN

    if customer.total_orders > 50:
        loyalty_discount = 0.015
    elif customer.total_orders > 20:
        loyalty_discount = 0.01
    elif customer.total_orders > 5:
        loyalty_discount = 0.005

    return {
        "base_discount": base_discount,
        "volume_discount": volume_discount,
        "loyalty_discount": loyalty_discount,
        "margin_floor": margin_floor,
    }


def _calculate_price(
    inventory: Inventory,
    weight: float,
    factor: Dict[str, float],
    strategy: str,
) -> float:
    """计算最终单价"""
    base_price = inventory.sale_price

    total_discount = factor["base_discount"] + factor["loyalty_discount"]

    if weight >= 100:
        total_discount += factor["volume_discount"] * 3
    elif weight >= 50:
        total_discount += factor["volume_discount"] * 2
    elif weight >= 20:
        total_discount += factor["volume_discount"]

    if strategy == "value":
        total_discount += 0.005
    elif strategy == "recommend":
        total_discount += 0.003

    total_discount = min(total_discount, settings.MAX_DISCOUNT_RATE)

    final_price = base_price * (1 - total_discount)

    min_price = inventory.cost_price * (1 + factor["margin_floor"])
    final_price = max(final_price, min_price)

    return round(final_price, 0)


def _build_quote_item(
    inventory: Inventory,
    inquiry: InquiryItem,
    unit_price: float,
    weight: float,
) -> QuoteItem:
    return QuoteItem(
        category=inventory.category_name,
        specification=inventory.specification,
        material=inventory.material,
        origin=inventory.origin,
        tolerance=inventory.tolerance,
        unit_weight=inventory.unit_weight,
        quantity=inquiry.quantity,
        weight=weight,
        unit_price=unit_price,
        total_price=round(unit_price * weight, 2),
        inventory_id=inventory.id,
        stock_available=inventory.stock_quantity,
    )


def _build_recommendation_remark(alt: Inventory, original: Inventory) -> str:
    parts = []
    if alt.origin and alt.origin != original.origin:
        parts.append(f"产地：{alt.origin}")
    if alt.material and alt.material != original.material:
        parts.append(f"材质：{alt.material}")
    price_diff = original.sale_price - alt.sale_price
    if price_diff > 0:
        parts.append(f"每吨可节省约¥{price_diff:.0f}")
    elif price_diff < 0:
        parts.append(f"每吨贵约¥{abs(price_diff):.0f}，但库存更充足")
    return "替代推荐：" + "，".join(parts) if parts else "相似商品推荐"


async def handle_negotiation(
    db: AsyncSession,
    items: List[dict],
    current_quote: Optional[Dict],
    target_price: Optional[float],
    round_num: int,
    max_rounds: int,
    customer_id: Optional[int] = None,
) -> Dict[str, Any]:
    """处理还价谈判"""
    if not current_quote or "options" not in current_quote:
        return {"message": "当前没有有效的报价信息，请重新询价。", "final": False}

    options = current_quote["options"]
    if not options:
        return {"message": "报价方案为空，请重新询价。", "final": False}

    current_option = options[0]
    current_total = current_option.get("total_amount", 0)

    customer = None
    if customer_id:
        result = await db.execute(select(Customer).where(Customer.id == customer_id))
        customer = result.scalar_one_or_none()

    max_discount = settings.MAX_DISCOUNT_RATE
    if customer and customer.customer_type == CustomerType.PROFIT:
        max_discount = 0.05
    elif customer and customer.customer_type == CustomerType.PRICE_SENSITIVE:
        max_discount = 0.10

    step_discount = max_discount / max(max_rounds, 1)
    round_discount = min(step_discount * round_num, max_discount)

    if target_price and current_total > 0:
        requested_discount = (current_total - target_price) / current_total

        if requested_discount <= 0:
            return {
                "message": "感谢您的理解！当前报价已经是非常优惠的价格了，确认下单吗？",
                "final": True,
                "adjusted_quote": current_quote,
            }

        if requested_discount > max_discount:
            achievable = current_total * (1 - round_discount)
            return {
                "message": (
                    f"您的目标价格超出了我们的调整范围。\n"
                    f"目前能给您的最大优惠是 ¥{achievable:,.2f}（原价 ¥{current_total:,.2f}）。\n"
                    f"降幅约 {round_discount*100:.1f}%，这已经是很大的让步了。"
                ),
                "final": round_num >= max_rounds,
                "adjusted_quote": _apply_discount(current_quote, round_discount),
            }

        actual_discount = min(requested_discount, round_discount)
        adjusted = _apply_discount(current_quote, actual_discount)
        new_total = adjusted["options"][0]["total_amount"]

        return {
            "message": (
                f"为您调整了价格！\n"
                f"原价：¥{current_total:,.2f}\n"
                f"调整后：¥{new_total:,.2f}\n"
                f"为您优惠了 ¥{current_total - new_total:,.2f}"
            ),
            "final": False,
            "adjusted_quote": adjusted,
        }

    adjusted = _apply_discount(current_quote, round_discount)
    new_total = adjusted["options"][0]["total_amount"]

    return {
        "message": (
            f"理解您的顾虑，为您重新核算了价格：\n"
            f"原价：¥{current_total:,.2f}\n"
            f"优惠价：¥{new_total:,.2f}\n"
            f"为您节省了 ¥{current_total - new_total:,.2f}"
        ),
        "final": False,
        "adjusted_quote": adjusted,
    }


def _apply_discount(quote: Dict, discount_rate: float) -> Dict:
    """对报价方案应用折扣"""
    import copy
    adjusted = copy.deepcopy(quote)

    for option in adjusted.get("options", []):
        new_total = 0
        for item in option.get("items", []):
            old_price = item.get("unit_price", 0)
            new_price = round(old_price * (1 - discount_rate), 0)
            item["unit_price"] = new_price
            weight = item.get("weight", 0) or 1
            item["total_price"] = round(new_price * weight, 2)
            new_total += item["total_price"]
        option["total_amount"] = round(new_total, 2)

    return adjusted
