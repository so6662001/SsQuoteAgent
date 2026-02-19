"""
库存管理 API
"""
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.database import get_db
from app.models.models import Inventory
from app.schemas.schemas import InventoryCreate, InventoryResponse

router = APIRouter(prefix="/api/inventory", tags=["库存管理"])


@router.get("/", response_model=List[InventoryResponse])
async def list_inventory(
    category: Optional[str] = Query(None, description="品类名称"),
    specification: Optional[str] = Query(None, description="规格"),
    available_only: bool = Query(True, description="仅显示有库存的"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    """查询库存列表"""
    query = select(Inventory)

    if available_only:
        query = query.where(Inventory.is_available == True, Inventory.stock_quantity > 0)
    if category:
        query = query.where(Inventory.category_name == category)
    if specification:
        query = query.where(Inventory.specification.contains(specification))

    query = query.offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(query)
    return result.scalars().all()


@router.post("/", response_model=InventoryResponse)
async def create_inventory(
    data: InventoryCreate,
    db: AsyncSession = Depends(get_db),
):
    """新增库存"""
    inv = Inventory(**data.model_dump())
    inv.is_available = True
    db.add(inv)
    await db.flush()
    await db.refresh(inv)
    return inv


@router.post("/batch")
async def batch_create_inventory(
    items: List[InventoryCreate],
    db: AsyncSession = Depends(get_db),
):
    """批量导入库存"""
    created = []
    for data in items:
        inv = Inventory(**data.model_dump(), is_available=True)
        db.add(inv)
        created.append(inv)
    await db.flush()
    return {"message": f"成功导入 {len(created)} 条库存记录"}
