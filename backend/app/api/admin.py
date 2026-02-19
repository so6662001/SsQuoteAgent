"""管理接口 - 品类配置、库存管理、客户管理"""

import logging
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.database import get_db
from app.models.category import Category, Inventory, Customer, Order, OrderItem

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/admin", tags=["admin"])


# ─── 品类管理 ───────────────────────────────────────────

class CategoryCreate(BaseModel):
    name: str
    code: str
    aliases: str = ""
    require_spec: bool = True
    require_material: bool = True
    require_origin: bool = False
    require_tolerance: bool = False
    require_quantity: bool = True
    spec_hint: str = ""
    material_hint: str = ""
    origin_hint: str = ""
    tolerance_hint: str = ""
    quantity_hint: str = ""
    default_material: str = ""
    default_origin: str = ""


@router.get("/categories")
async def list_categories(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Category).where(Category.is_active == True))
    cats = result.scalars().all()
    return [
        {
            "id": c.id, "name": c.name, "code": c.code, "aliases": c.aliases,
            "require_spec": c.require_spec, "require_material": c.require_material,
            "require_origin": c.require_origin, "require_tolerance": c.require_tolerance,
            "require_quantity": c.require_quantity,
            "default_material": c.default_material, "default_origin": c.default_origin,
        }
        for c in cats
    ]


@router.post("/categories")
async def create_category(data: CategoryCreate, db: AsyncSession = Depends(get_db)):
    cat = Category(**data.model_dump())
    db.add(cat)
    await db.commit()
    await db.refresh(cat)
    return {"id": cat.id, "name": cat.name}


@router.put("/categories/{cat_id}")
async def update_category(cat_id: int, data: CategoryCreate, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Category).where(Category.id == cat_id))
    cat = result.scalar_one_or_none()
    if not cat:
        raise HTTPException(404, "品类不存在")
    for k, v in data.model_dump().items():
        setattr(cat, k, v)
    await db.commit()
    return {"id": cat.id, "name": cat.name}


# ─── 库存管理 ───────────────────────────────────────────

class InventoryCreate(BaseModel):
    category_code: str
    category_name: str
    spec: str
    material: str = ""
    origin: str = ""
    tolerance: str = ""
    unit_weight: float = 0
    stock_quantity: float = 0
    warehouse: str = ""
    cost_price: float = 0
    sale_price: float = 0
    min_sale_price: float = 0
    remark: str = ""


@router.get("/inventory")
async def list_inventory(
    category: Optional[str] = None,
    page: int = Query(1, ge=1),
    size: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Inventory).where(Inventory.is_available == True)
    if category:
        stmt = stmt.where(Inventory.category_name == category)
    stmt = stmt.offset((page - 1) * size).limit(size)
    result = await db.execute(stmt)
    items = result.scalars().all()
    return [
        {
            "id": inv.id, "category_code": inv.category_code,
            "category_name": inv.category_name, "spec": inv.spec,
            "material": inv.material, "origin": inv.origin,
            "tolerance": inv.tolerance, "stock_quantity": inv.stock_quantity,
            "sale_price": inv.sale_price, "warehouse": inv.warehouse,
        }
        for inv in items
    ]


@router.post("/inventory")
async def create_inventory(data: InventoryCreate, db: AsyncSession = Depends(get_db)):
    inv = Inventory(**data.model_dump(), is_available=True)
    db.add(inv)
    await db.commit()
    await db.refresh(inv)
    return {"id": inv.id}


@router.post("/inventory/batch")
async def batch_create_inventory(items: list[InventoryCreate], db: AsyncSession = Depends(get_db)):
    created = []
    for data in items:
        inv = Inventory(**data.model_dump(), is_available=True)
        db.add(inv)
        created.append(inv)
    await db.commit()
    return {"count": len(created)}


# ─── 客户管理 ───────────────────────────────────────────

class CustomerCreate(BaseModel):
    name: str
    contact: str = ""
    phone: str = ""
    wecom_userid: str = ""
    customer_type: str = "normal"
    credit_level: str = "normal"


@router.get("/customers")
async def list_customers(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Customer).where(Customer.is_active == True))
    custs = result.scalars().all()
    return [
        {
            "id": c.id, "name": c.name, "contact": c.contact,
            "phone": c.phone, "customer_type": c.customer_type,
            "wecom_userid": c.wecom_userid,
        }
        for c in custs
    ]


@router.post("/customers")
async def create_customer(data: CustomerCreate, db: AsyncSession = Depends(get_db)):
    cust = Customer(**data.model_dump())
    db.add(cust)
    await db.commit()
    await db.refresh(cust)
    return {"id": cust.id, "name": cust.name}


# ─── 订单查询 ───────────────────────────────────────────

@router.get("/orders")
async def list_orders(
    customer_id: Optional[int] = None,
    page: int = Query(1, ge=1),
    size: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Order)
    if customer_id:
        stmt = stmt.where(Order.customer_id == customer_id)
    stmt = stmt.order_by(Order.id.desc()).offset((page - 1) * size).limit(size)
    result = await db.execute(stmt)
    orders = result.scalars().all()
    return [
        {
            "id": o.id, "order_no": o.order_no, "customer_id": o.customer_id,
            "total_amount": o.total_amount, "status": o.status,
            "external_order_url": o.external_order_url,
            "created_at": o.created_at,
        }
        for o in orders
    ]


@router.get("/orders/{order_no}")
async def get_order_detail(order_no: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Order).where(Order.order_no == order_no))
    order = result.scalar_one_or_none()
    if not order:
        raise HTTPException(404, "订单不存在")

    items_result = await db.execute(select(OrderItem).where(OrderItem.order_id == order.id))
    items = items_result.scalars().all()

    return {
        "order": {
            "id": order.id, "order_no": order.order_no,
            "total_amount": order.total_amount, "status": order.status,
            "created_at": order.created_at,
        },
        "items": [
            {
                "category_name": it.category_name, "spec": it.spec,
                "material": it.material, "origin": it.origin,
                "quantity": it.quantity, "unit_price": it.unit_price,
                "amount": it.amount,
            }
            for it in items
        ],
    }
