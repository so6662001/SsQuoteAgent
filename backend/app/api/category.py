"""
品类配置 API
"""
from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.database import get_db
from app.models.models import ProductCategory
from app.schemas.schemas import CategoryConfig, CategoryConfigResponse
from app.services.category_service import get_all_categories

router = APIRouter(prefix="/api/categories", tags=["品类配置"])


@router.get("/", response_model=List[CategoryConfigResponse])
async def list_categories(
    db: AsyncSession = Depends(get_db),
):
    """获取所有品类配置"""
    categories = await get_all_categories(db)
    return [
        CategoryConfigResponse(
            id=cat.id,
            name=cat.name,
            code=cat.code,
            required_fields=cat.required_fields or [],
            optional_fields=cat.optional_fields or [],
            spec_pattern=cat.spec_pattern,
            aliases=cat.aliases or [],
            is_active=cat.is_active,
        )
        for cat in categories
    ]


@router.post("/")
async def create_category(
    data: CategoryConfig,
    db: AsyncSession = Depends(get_db),
):
    """新增品类配置"""
    cat = ProductCategory(
        name=data.name,
        code=data.code,
        required_fields=data.required_fields,
        optional_fields=data.optional_fields,
        spec_pattern=data.spec_pattern,
        aliases=data.aliases,
        is_active=True,
    )
    db.add(cat)
    await db.flush()
    return {"message": f"品类 {data.name} 创建成功", "id": cat.id}


@router.put("/{category_id}")
async def update_category(
    category_id: int,
    data: CategoryConfig,
    db: AsyncSession = Depends(get_db),
):
    """更新品类配置"""
    result = await db.execute(
        select(ProductCategory).where(ProductCategory.id == category_id)
    )
    cat = result.scalar_one_or_none()
    if not cat:
        raise HTTPException(status_code=404, detail="品类不存在")

    cat.name = data.name
    cat.code = data.code
    cat.required_fields = data.required_fields
    cat.optional_fields = data.optional_fields
    cat.spec_pattern = data.spec_pattern
    cat.aliases = data.aliases
    await db.flush()
    return {"message": f"品类 {data.name} 更新成功"}
