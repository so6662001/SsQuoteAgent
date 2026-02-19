"""初始化示例数据 - 品类配置、库存、客户"""

import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

from app.models.database import init_db, async_session_factory
from app.models.category import Category, Inventory, Customer


CATEGORIES = [
    {
        "name": "螺纹钢", "code": "LWG", "aliases": "螺纹,抗震螺纹,螺纹钢筋",
        "require_spec": True, "require_material": True, "require_origin": False,
        "require_tolerance": False, "require_quantity": True,
        "spec_hint": "请提供螺纹钢的直径规格（如 Φ12、Φ20 等）",
        "material_hint": "请提供材质（如 HRB400E、HRB500E）",
        "default_material": "HRB400E",
    },
    {
        "name": "线材", "code": "XC", "aliases": "盘螺,盘圆,高线,线材盘螺",
        "require_spec": True, "require_material": True, "require_origin": False,
        "require_tolerance": False, "require_quantity": True,
        "default_material": "HRB400E",
    },
    {
        "name": "热轧卷板", "code": "RZJB", "aliases": "热卷,热轧板卷,热轧,热板",
        "require_spec": True, "require_material": True, "require_origin": True,
        "require_tolerance": False, "require_quantity": True,
        "spec_hint": "请提供热卷的厚度*宽度（如 3.0*1250*C）",
        "material_hint": "请提供材质（如 Q235B、SPHC）",
        "origin_hint": "请提供产地/钢厂（如 沙钢、马钢）",
        "default_material": "Q235B",
    },
    {
        "name": "冷轧卷板", "code": "LZJB", "aliases": "冷卷,冷轧板卷,冷轧,冷板",
        "require_spec": True, "require_material": True, "require_origin": True,
        "require_tolerance": False, "require_quantity": True,
        "default_material": "SPCC",
    },
    {
        "name": "中厚板", "code": "ZHB", "aliases": "中板,厚板,开平板,普板",
        "require_spec": True, "require_material": True, "require_origin": True,
        "require_tolerance": True, "require_quantity": True,
        "spec_hint": "请提供厚度*宽度*长度（如 10*2000*8000）",
        "tolerance_hint": "请说明负差要求（如 国标、非标、过磅）",
        "default_material": "Q235B",
    },
    {
        "name": "H型钢", "code": "HXG", "aliases": "H钢,型钢H型",
        "require_spec": True, "require_material": True, "require_origin": False,
        "require_tolerance": False, "require_quantity": True,
        "spec_hint": "请提供H型钢规格（如 HW200*200、HN400*200）",
        "default_material": "Q235B",
    },
    {
        "name": "槽钢", "code": "CG", "aliases": "槽钢,普通槽钢",
        "require_spec": True, "require_material": False, "require_origin": False,
        "require_tolerance": False, "require_quantity": True,
        "spec_hint": "请提供槽钢型号（如 10#、16#）",
    },
    {
        "name": "角钢", "code": "JG", "aliases": "角钢,等边角钢,不等边角钢",
        "require_spec": True, "require_material": False, "require_origin": False,
        "require_tolerance": False, "require_quantity": True,
    },
    {
        "name": "无缝管", "code": "WFG", "aliases": "无缝钢管,无缝管",
        "require_spec": True, "require_material": True, "require_origin": True,
        "require_tolerance": True, "require_quantity": True,
        "spec_hint": "请提供外径*壁厚（如 Φ89*4.5）",
        "default_material": "20#",
    },
    {
        "name": "镀锌管", "code": "DXG", "aliases": "镀锌钢管,镀锌,白管",
        "require_spec": True, "require_material": False, "require_origin": False,
        "require_tolerance": False, "require_quantity": True,
        "spec_hint": "请提供规格（如 DN50、Φ48*3.5）",
    },
]

INVENTORY = [
    {"category_code": "LWG", "category_name": "螺纹钢", "spec": "Φ12", "material": "HRB400E", "origin": "沙钢", "stock_quantity": 200, "cost_price": 3600, "sale_price": 3780, "min_sale_price": 3650, "warehouse": "张家港"},
    {"category_code": "LWG", "category_name": "螺纹钢", "spec": "Φ16", "material": "HRB400E", "origin": "沙钢", "stock_quantity": 350, "cost_price": 3550, "sale_price": 3720, "min_sale_price": 3600, "warehouse": "张家港"},
    {"category_code": "LWG", "category_name": "螺纹钢", "spec": "Φ20", "material": "HRB400E", "origin": "沙钢", "stock_quantity": 280, "cost_price": 3520, "sale_price": 3700, "min_sale_price": 3580, "warehouse": "张家港"},
    {"category_code": "LWG", "category_name": "螺纹钢", "spec": "Φ20", "material": "HRB400E", "origin": "永钢", "stock_quantity": 150, "cost_price": 3500, "sale_price": 3680, "min_sale_price": 3560, "warehouse": "常州"},
    {"category_code": "LWG", "category_name": "螺纹钢", "spec": "Φ25", "material": "HRB400E", "origin": "中天", "stock_quantity": 180, "cost_price": 3530, "sale_price": 3710, "min_sale_price": 3590, "warehouse": "南通"},
    {"category_code": "LWG", "category_name": "螺纹钢", "spec": "Φ12", "material": "HRB500E", "origin": "马钢", "stock_quantity": 100, "cost_price": 3700, "sale_price": 3900, "min_sale_price": 3780, "warehouse": "马鞍山"},
    {"category_code": "LWG", "category_name": "螺纹钢", "spec": "Φ16", "material": "HRB500E", "origin": "马钢", "stock_quantity": 80, "cost_price": 3680, "sale_price": 3880, "min_sale_price": 3750, "warehouse": "马鞍山"},

    {"category_code": "XC", "category_name": "线材", "spec": "Φ6.5", "material": "HPB300", "origin": "沙钢", "stock_quantity": 120, "cost_price": 3800, "sale_price": 4000, "min_sale_price": 3880, "warehouse": "张家港"},
    {"category_code": "XC", "category_name": "线材", "spec": "Φ8", "material": "HRB400E", "origin": "中天", "stock_quantity": 200, "cost_price": 3650, "sale_price": 3850, "min_sale_price": 3720, "warehouse": "南通"},

    {"category_code": "RZJB", "category_name": "热轧卷板", "spec": "3.0*1250*C", "material": "Q235B", "origin": "沙钢", "stock_quantity": 500, "cost_price": 3400, "sale_price": 3600, "min_sale_price": 3480, "warehouse": "张家港"},
    {"category_code": "RZJB", "category_name": "热轧卷板", "spec": "4.0*1500*C", "material": "Q235B", "origin": "马钢", "stock_quantity": 300, "cost_price": 3380, "sale_price": 3580, "min_sale_price": 3460, "warehouse": "马鞍山"},
    {"category_code": "RZJB", "category_name": "热轧卷板", "spec": "5.0*1500*C", "material": "Q235B", "origin": "鞍钢", "stock_quantity": 250, "cost_price": 3350, "sale_price": 3550, "min_sale_price": 3420, "warehouse": "上海"},
    {"category_code": "RZJB", "category_name": "热轧卷板", "spec": "3.0*1250*C", "material": "SPHC", "origin": "宝钢", "stock_quantity": 180, "cost_price": 3500, "sale_price": 3720, "min_sale_price": 3600, "warehouse": "上海"},

    {"category_code": "ZHB", "category_name": "中厚板", "spec": "10*2000*8000", "material": "Q235B", "origin": "沙钢", "tolerance": "国标", "stock_quantity": 150, "cost_price": 3500, "sale_price": 3750, "min_sale_price": 3600, "warehouse": "张家港"},
    {"category_code": "ZHB", "category_name": "中厚板", "spec": "20*2200*10000", "material": "Q345B", "origin": "鞍钢", "tolerance": "国标", "stock_quantity": 100, "cost_price": 3600, "sale_price": 3850, "min_sale_price": 3700, "warehouse": "上海"},
    {"category_code": "ZHB", "category_name": "中厚板", "spec": "10*2000*8000", "material": "Q235B", "origin": "日照", "tolerance": "非标", "stock_quantity": 200, "cost_price": 3400, "sale_price": 3650, "min_sale_price": 3500, "warehouse": "日照"},

    {"category_code": "HXG", "category_name": "H型钢", "spec": "HW200*200", "material": "Q235B", "origin": "马钢", "stock_quantity": 80, "cost_price": 3700, "sale_price": 3950, "min_sale_price": 3800, "warehouse": "马鞍山"},
    {"category_code": "HXG", "category_name": "H型钢", "spec": "HN400*200", "material": "Q235B", "origin": "日照", "stock_quantity": 60, "cost_price": 3680, "sale_price": 3920, "min_sale_price": 3780, "warehouse": "日照"},

    {"category_code": "CG", "category_name": "槽钢", "spec": "10#", "material": "Q235B", "origin": "唐山", "stock_quantity": 90, "cost_price": 3600, "sale_price": 3850, "min_sale_price": 3700, "warehouse": "上海"},
    {"category_code": "CG", "category_name": "槽钢", "spec": "16#", "material": "Q235B", "origin": "唐山", "stock_quantity": 70, "cost_price": 3620, "sale_price": 3870, "min_sale_price": 3720, "warehouse": "上海"},
]

CUSTOMERS = [
    {"name": "上海建工集团", "contact": "张经理", "phone": "13800138001", "customer_type": "profit", "credit_level": "vip", "wecom_userid": "zhangsan"},
    {"name": "南通恒达建材", "contact": "李总", "phone": "13800138002", "customer_type": "price_sensitive", "credit_level": "normal", "wecom_userid": "lisi"},
    {"name": "苏州华信钢贸", "contact": "王工", "phone": "13800138003", "customer_type": "normal", "credit_level": "normal", "wecom_userid": "wangwu"},
]


async def seed():
    os.makedirs("data", exist_ok=True)
    await init_db()

    async with async_session_factory() as db:
        existing = (await db.execute(
            __import__("sqlalchemy").select(Category).limit(1)
        )).scalar_one_or_none()
        if existing:
            print("数据已存在，跳过初始化")
            return

        for cat_data in CATEGORIES:
            db.add(Category(**cat_data))

        for inv_data in INVENTORY:
            db.add(Inventory(**inv_data, is_available=True))

        for cust_data in CUSTOMERS:
            db.add(Customer(**cust_data, is_active=True))

        await db.commit()
        print(f"初始化完成: {len(CATEGORIES)}个品类, {len(INVENTORY)}条库存, {len(CUSTOMERS)}个客户")


if __name__ == "__main__":
    asyncio.run(seed())
