"""
钢铁贸易报价机器人 - FastAPI 主应用
"""
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from loguru import logger
import os

from app.core.config import settings
from app.core.database import init_db, async_session
from app.api import chat, wecom, inventory, customer, category, order


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info(f"启动 {settings.APP_NAME} v{settings.APP_VERSION}")
    os.makedirs("data", exist_ok=True)
    await init_db()
    await _init_demo_data()
    yield
    logger.info("应用关闭")


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="面向钢铁贸易公司销售员的智能报价机器人",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(chat.router)
app.include_router(wecom.router)
app.include_router(inventory.router)
app.include_router(customer.router)
app.include_router(category.router)
app.include_router(order.router)

frontend_path = os.path.join(os.path.dirname(__file__), "..", "..", "frontend", "dist")
if os.path.exists(frontend_path):
    app.mount("/", StaticFiles(directory=frontend_path, html=True), name="frontend")


@app.get("/api/health")
async def health_check():
    return {"status": "ok", "app": settings.APP_NAME, "version": settings.APP_VERSION}


async def _init_demo_data():
    """初始化演示数据"""
    from app.services.category_service import init_categories
    from app.models.models import Inventory, Customer, CustomerType
    from sqlalchemy import select

    async with async_session() as db:
        await init_categories(db)

        result = await db.execute(select(Inventory).limit(1))
        if result.scalar_one_or_none() is not None:
            return

        logger.info("初始化演示库存数据...")
        demo_inventories = [
            # 螺纹钢
            Inventory(category_id=1, category_name="螺纹钢", specification="Φ12", material="HRB400E", origin="沙钢", stock_quantity=500, cost_price=3650, sale_price=3850, min_price=3720, warehouse="南京仓"),
            Inventory(category_id=1, category_name="螺纹钢", specification="Φ16", material="HRB400E", origin="沙钢", stock_quantity=800, cost_price=3600, sale_price=3800, min_price=3680, warehouse="南京仓"),
            Inventory(category_id=1, category_name="螺纹钢", specification="Φ20", material="HRB400E", origin="沙钢", stock_quantity=1000, cost_price=3580, sale_price=3780, min_price=3660, warehouse="南京仓"),
            Inventory(category_id=1, category_name="螺纹钢", specification="Φ25", material="HRB400E", origin="沙钢", stock_quantity=600, cost_price=3580, sale_price=3780, min_price=3660, warehouse="南京仓"),
            Inventory(category_id=1, category_name="螺纹钢", specification="Φ20", material="HRB400E", origin="永钢", stock_quantity=700, cost_price=3560, sale_price=3750, min_price=3630, warehouse="南京仓"),
            Inventory(category_id=1, category_name="螺纹钢", specification="Φ20", material="HRB400E", origin="中天钢铁", stock_quantity=450, cost_price=3550, sale_price=3740, min_price=3620, warehouse="南京仓"),
            Inventory(category_id=1, category_name="螺纹钢", specification="Φ16", material="HRB400E", origin="永钢", stock_quantity=350, cost_price=3580, sale_price=3770, min_price=3650, warehouse="南京仓"),
            Inventory(category_id=1, category_name="螺纹钢", specification="Φ12", material="HRB400E", origin="中天钢铁", stock_quantity=280, cost_price=3630, sale_price=3830, min_price=3700, warehouse="南京仓"),
            # 热轧卷板
            Inventory(category_id=3, category_name="热轧卷板", specification="3.0*1500", material="Q235B", origin="沙钢", stock_quantity=300, cost_price=3800, sale_price=4050, min_price=3900, warehouse="南京仓"),
            Inventory(category_id=3, category_name="热轧卷板", specification="4.75*1500", material="Q235B", origin="沙钢", stock_quantity=450, cost_price=3750, sale_price=3980, min_price=3850, warehouse="南京仓"),
            Inventory(category_id=3, category_name="热轧卷板", specification="5.75*1500", material="Q235B", origin="马钢", stock_quantity=200, cost_price=3720, sale_price=3950, min_price=3820, warehouse="南京仓"),
            Inventory(category_id=3, category_name="热轧卷板", specification="3.0*1500", material="Q235B", origin="马钢", stock_quantity=180, cost_price=3780, sale_price=4020, min_price=3880, warehouse="南京仓"),
            # H型钢
            Inventory(category_id=6, category_name="H型钢", specification="200*200*8*12", material="Q235B", origin="马钢", stock_quantity=200, cost_price=3900, sale_price=4150, min_price=4000, warehouse="南京仓"),
            Inventory(category_id=6, category_name="H型钢", specification="300*300*10*15", material="Q235B", origin="莱钢", stock_quantity=150, cost_price=3950, sale_price=4200, min_price=4050, warehouse="南京仓"),
            Inventory(category_id=6, category_name="H型钢", specification="200*200*8*12", material="Q235B", origin="日照钢铁", stock_quantity=180, cost_price=3880, sale_price=4120, min_price=3980, warehouse="南京仓"),
            # 中厚板
            Inventory(category_id=5, category_name="中厚板", specification="20*2200*8000", material="Q235B", origin="沙钢", stock_quantity=100, cost_price=3850, sale_price=4100, min_price=3950, warehouse="南京仓"),
            Inventory(category_id=5, category_name="中厚板", specification="16*2200*8000", material="Q345B", origin="南钢", stock_quantity=80, cost_price=4000, sale_price=4280, min_price=4120, warehouse="南京仓"),
            # 角钢
            Inventory(category_id=7, category_name="角钢", specification="50*5", material="Q235B", origin="马钢", stock_quantity=100, cost_price=3700, sale_price=3950, min_price=3800, warehouse="南京仓"),
            Inventory(category_id=7, category_name="角钢", specification="75*6", material="Q235B", origin="唐钢", stock_quantity=80, cost_price=3750, sale_price=4000, min_price=3850, warehouse="南京仓"),
            # 槽钢
            Inventory(category_id=8, category_name="槽钢", specification="10#", material="Q235B", origin="马钢", stock_quantity=120, cost_price=3720, sale_price=3970, min_price=3820, warehouse="南京仓"),
            Inventory(category_id=8, category_name="槽钢", specification="14#", material="Q235B", origin="莱钢", stock_quantity=90, cost_price=3750, sale_price=4000, min_price=3850, warehouse="南京仓"),
            # 方管
            Inventory(category_id=12, category_name="方管", specification="40*40*2.5", material="Q235B", origin="友发", stock_quantity=200, cost_price=4200, sale_price=4500, min_price=4320, warehouse="南京仓"),
            Inventory(category_id=12, category_name="方管", specification="50*50*3", material="Q235B", origin="友发", stock_quantity=150, cost_price=4180, sale_price=4480, min_price=4300, warehouse="南京仓"),
        ]

        for inv in demo_inventories:
            db.add(inv)

        demo_customers = [
            Customer(name="张三", company="建筑工程有限公司", phone="13800138001", customer_type=CustomerType.PROFIT, total_orders=35, total_amount=2500000, avg_order_amount=71428, price_sensitivity=0.3),
            Customer(name="李四", company="钢结构安装公司", phone="13800138002", customer_type=CustomerType.PRICE_SENSITIVE, total_orders=80, total_amount=5000000, avg_order_amount=62500, price_sensitivity=0.8),
            Customer(name="王五", company="建材贸易商行", phone="13800138003", customer_type=CustomerType.NEW, total_orders=2, total_amount=150000, avg_order_amount=75000, price_sensitivity=0.5),
        ]

        for cust in demo_customers:
            db.add(cust)

        await db.commit()
        logger.info("演示数据初始化完成")
