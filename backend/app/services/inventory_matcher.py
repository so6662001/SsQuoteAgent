"""
库存匹配引擎
从库存表中查找匹配的商品，支持精确匹配和模糊匹配
"""
from typing import List, Optional, Dict, Tuple
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_
from loguru import logger

from app.models.models import Inventory, ProductCategory
from app.schemas.schemas import InquiryItem


async def find_matching_inventory(
    db: AsyncSession,
    item: InquiryItem,
    limit: int = 10,
) -> List[Inventory]:
    """查找匹配的库存"""
    conditions = [Inventory.is_available == True, Inventory.stock_quantity > 0]

    if item.category:
        conditions.append(Inventory.category_name == item.category)

    if item.specification:
        spec_normalized = _normalize_spec(item.specification)
        conditions.append(
            or_(
                Inventory.specification == item.specification,
                Inventory.specification == spec_normalized,
                Inventory.specification.contains(spec_normalized.replace("Φ", "")),
            )
        )

    if item.material:
        conditions.append(Inventory.material == item.material)

    if item.origin:
        conditions.append(Inventory.origin.contains(item.origin))

    result = await db.execute(
        select(Inventory)
        .where(and_(*conditions))
        .order_by(Inventory.sale_price.asc())
        .limit(limit)
    )
    matches = list(result.scalars().all())

    if not matches and item.material:
        conditions_no_material = [c for c in conditions if "material" not in str(c)]
        result = await db.execute(
            select(Inventory)
            .where(and_(*conditions_no_material))
            .order_by(Inventory.sale_price.asc())
            .limit(limit)
        )
        matches = list(result.scalars().all())

    if not matches and item.origin:
        conditions_no_origin = [
            c for c in conditions
            if "origin" not in str(c) and "material" not in str(c)
        ]
        if item.material:
            conditions_no_origin.append(Inventory.material == item.material)
        result = await db.execute(
            select(Inventory)
            .where(and_(*conditions_no_origin))
            .order_by(Inventory.sale_price.asc())
            .limit(limit)
        )
        matches = list(result.scalars().all())

    return matches


async def find_similar_inventory(
    db: AsyncSession,
    item: InquiryItem,
    exclude_ids: List[int] = None,
    limit: int = 5,
) -> List[Inventory]:
    """查找相似替代商品（不同产地/材质但同品类同规格）"""
    conditions = [
        Inventory.is_available == True,
        Inventory.stock_quantity > 0,
        Inventory.category_name == item.category,
    ]

    if exclude_ids:
        conditions.append(Inventory.id.notin_(exclude_ids))

    if item.specification:
        spec_normalized = _normalize_spec(item.specification)
        conditions.append(
            or_(
                Inventory.specification == item.specification,
                Inventory.specification == spec_normalized,
                Inventory.specification.contains(spec_normalized.replace("Φ", "")),
            )
        )

    result = await db.execute(
        select(Inventory)
        .where(and_(*conditions))
        .order_by(Inventory.sale_price.asc())
        .limit(limit)
    )
    return list(result.scalars().all())


def _normalize_spec(spec: str) -> str:
    """规格标准化"""
    spec = spec.strip()
    spec = spec.replace("φ", "Φ").replace("ф", "Φ")
    spec = spec.replace("×", "*").replace("X", "*").replace("x", "*")
    return spec


def calculate_weight_from_quantity(
    inventory: Inventory, quantity: float
) -> float:
    """根据单重和数量计算重量"""
    if inventory.unit_weight and quantity:
        return (inventory.unit_weight * quantity) / 1000
    return 0.0


def check_stock_availability(
    inventory: Inventory, required_weight: float
) -> Tuple[bool, float]:
    """检查库存是否足够"""
    available = inventory.stock_quantity >= required_weight
    shortage = max(0, required_weight - inventory.stock_quantity)
    return available, shortage
