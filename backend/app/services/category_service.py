import json
from pathlib import Path
from typing import List, Optional, Dict
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.models.models import ProductCategory
from app.schemas.schemas import CategoryConfig


CONFIG_PATH = Path(__file__).parent.parent.parent.parent / "config" / "category_config.json"

# 品类字段描述映射
FIELD_LABELS = {
    "specification": "规格",
    "material": "材质",
    "origin": "产地",
    "tolerance": "负差要求",
    "unit_weight": "单重",
    "quantity_or_weight": "数量或重量",
    "quantity": "数量",
    "weight": "重量",
}


def load_category_config() -> List[CategoryConfig]:
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    return [CategoryConfig(**cat) for cat in data["categories"]]


async def init_categories(db: AsyncSession):
    """初始化品类配置到数据库"""
    configs = load_category_config()
    for cfg in configs:
        existing = await db.execute(
            select(ProductCategory).where(ProductCategory.code == cfg.code)
        )
        if existing.scalar_one_or_none() is None:
            cat = ProductCategory(
                name=cfg.name,
                code=cfg.code,
                required_fields=cfg.required_fields,
                optional_fields=cfg.optional_fields,
                spec_pattern=cfg.spec_pattern,
                aliases=cfg.aliases,
                is_active=True,
            )
            db.add(cat)
    await db.commit()


async def get_all_categories(db: AsyncSession) -> List[ProductCategory]:
    result = await db.execute(
        select(ProductCategory).where(ProductCategory.is_active == True)
    )
    return result.scalars().all()


async def get_category_by_name(db: AsyncSession, name: str) -> Optional[ProductCategory]:
    """通过名称或别名查找品类"""
    result = await db.execute(
        select(ProductCategory).where(ProductCategory.is_active == True)
    )
    categories = result.scalars().all()

    for cat in categories:
        if cat.name == name:
            return cat
        if cat.aliases and name in cat.aliases:
            return cat
    return None


def get_missing_fields_description(category: ProductCategory, provided_fields: Dict) -> List[Dict]:
    """检查并返回缺失的必填字段及其描述"""
    missing = []
    required = category.required_fields or []

    for field in required:
        if field == "quantity_or_weight":
            if not provided_fields.get("quantity") and not provided_fields.get("weight"):
                missing.append({
                    "field": "quantity_or_weight",
                    "label": "数量或重量",
                    "hint": "请提供需要的数量（如50根）或重量（如20吨）"
                })
        elif not provided_fields.get(field):
            missing.append({
                "field": field,
                "label": FIELD_LABELS.get(field, field),
                "hint": _get_field_hint(field, category)
            })
    return missing


def _get_field_hint(field: str, category: ProductCategory) -> str:
    hints = {
        "specification": f"请提供{category.name}的规格（{category.spec_pattern or ''}）",
        "material": f"请提供{category.name}的材质（如Q235B、HRB400E等）",
        "origin": f"请提供产地或厂家（如沙钢、永钢、中天等）",
        "tolerance": "请提供负差要求（如国标负差、过磅等）",
        "unit_weight": "请提供单重要求（kg）",
    }
    return hints.get(field, f"请提供{FIELD_LABELS.get(field, field)}")
