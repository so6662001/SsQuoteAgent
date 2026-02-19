"""品类配置服务 - 管理品类及其字段要求"""

import logging
from typing import Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.category import Category
from app.schemas.quote import InquiryItem

logger = logging.getLogger(__name__)

FIELD_NAME_MAP = {
    "spec": "规格",
    "material": "材质",
    "origin": "产地",
    "tolerance": "负差/单重要求",
    "quantity": "数量/重量",
}


class CategoryService:

    async def get_all_categories(self, db: AsyncSession) -> list[Category]:
        result = await db.execute(select(Category).where(Category.is_active == True))
        return list(result.scalars().all())

    async def get_category_by_name(self, db: AsyncSession, name: str) -> Optional[Category]:
        all_cats = await self.get_all_categories(db)
        for cat in all_cats:
            if cat.name == name:
                return cat
            aliases = [a.strip() for a in (cat.aliases or "").split(",") if a.strip()]
            if name in aliases:
                return cat
        return None

    async def get_category_by_code(self, db: AsyncSession, code: str) -> Optional[Category]:
        result = await db.execute(select(Category).where(Category.code == code, Category.is_active == True))
        return result.scalar_one_or_none()

    def get_required_fields(self, category: Category) -> list[str]:
        """根据品类配置获取必填字段列表"""
        fields = []
        if category.require_spec:
            fields.append("spec")
        if category.require_material:
            fields.append("material")
        if category.require_origin:
            fields.append("origin")
        if category.require_tolerance:
            fields.append("tolerance")
        if category.require_quantity:
            fields.append("quantity")
        return fields

    def get_missing_fields(self, category: Category, item: InquiryItem) -> list[str]:
        """检查询价项中缺少的必填字段"""
        required = self.get_required_fields(category)
        missing = []
        for field in required:
            val = getattr(item, field, None)
            if val is None or (isinstance(val, str) and val.strip() == ""):
                missing.append(field)
        return missing

    def get_field_hint(self, category: Category, field: str) -> str:
        """获取字段的提示语"""
        hint_map = {
            "spec": category.spec_hint or f"请提供{category.name}的规格（如：Φ20、3.0*1250*C等）",
            "material": category.material_hint or f"请提供{category.name}的材质（如：HRB400E、Q235B等）",
            "origin": category.origin_hint or f"请提供{category.name}的产地/厂家（如：沙钢、永钢等）",
            "tolerance": category.tolerance_hint or f"请提供{category.name}的负差/单重要求（如：国标、非标等）",
            "quantity": category.quantity_hint or f"请提供{category.name}的采购数量（如：100吨、50件等）",
        }
        return hint_map.get(field, f"请提供{FIELD_NAME_MAP.get(field, field)}")

    def build_supplement_question(self, category: Category, missing_fields: list[str]) -> str:
        """构建补充信息的提问"""
        if not missing_fields:
            return ""

        hints = []
        for i, field in enumerate(missing_fields, 1):
            hint = self.get_field_hint(category, field)
            hints.append(f"{i}. {hint}")

        return f"关于 **{category.name}**，还需要您补充以下信息：\n" + "\n".join(hints)


category_service = CategoryService()
