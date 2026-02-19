"""
客户管理 API
"""
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.database import get_db
from app.models.models import Customer, CustomerType
from app.schemas.schemas import CustomerCreate, CustomerResponse

router = APIRouter(prefix="/api/customers", tags=["客户管理"])


@router.get("/", response_model=List[CustomerResponse])
async def list_customers(
    customer_type: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    """查询客户列表"""
    query = select(Customer)
    if customer_type:
        query = query.where(Customer.customer_type == customer_type)
    query = query.offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(query)
    return result.scalars().all()


@router.post("/", response_model=CustomerResponse)
async def create_customer(
    data: CustomerCreate,
    db: AsyncSession = Depends(get_db),
):
    """创建客户"""
    customer = Customer(
        name=data.name,
        company=data.company,
        phone=data.phone,
        wecom_userid=data.wecom_userid,
        customer_type=CustomerType(data.customer_type) if data.customer_type else CustomerType.NEW,
    )
    db.add(customer)
    await db.flush()
    await db.refresh(customer)
    return customer


@router.get("/{customer_id}", response_model=CustomerResponse)
async def get_customer(
    customer_id: int,
    db: AsyncSession = Depends(get_db),
):
    """获取客户详情"""
    result = await db.execute(select(Customer).where(Customer.id == customer_id))
    customer = result.scalar_one_or_none()
    if not customer:
        raise HTTPException(status_code=404, detail="客户不存在")
    return customer
