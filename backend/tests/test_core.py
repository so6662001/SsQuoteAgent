"""核心功能测试"""

import asyncio
import os
import sys

import pytest
import pytest_asyncio

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.schemas.quote import (
    InquiryItem, SessionData, SessionState, IncomingMessage,
    ChannelType, MessageType, QuoteOption,
)
from app.services.session_service import session_service
from app.services.category_service import category_service
from app.services.quote_engine import quote_engine
from app.models.database import init_db, async_session_factory, engine, Base
from app.models.category import Category, Inventory, Customer


@pytest_asyncio.fixture(scope="module", autouse=True)
async def setup_db():
    """Setup test DB with sample data"""
    os.makedirs("data", exist_ok=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

    async with async_session_factory() as db:
        db.add(Category(
            name="螺纹钢", code="LWG", aliases="螺纹,抗震螺纹",
            require_spec=True, require_material=True,
            require_origin=False, require_tolerance=False,
            require_quantity=True, default_material="HRB400E",
        ))
        db.add(Category(
            name="热轧卷板", code="RZJB", aliases="热卷,热轧",
            require_spec=True, require_material=True,
            require_origin=True, require_tolerance=False,
            require_quantity=True, default_material="Q235B",
        ))
        db.add(Category(
            name="槽钢", code="CG", aliases="槽钢",
            require_spec=True, require_material=False,
            require_origin=False, require_tolerance=False,
            require_quantity=True,
        ))

        db.add(Inventory(
            category_code="LWG", category_name="螺纹钢", spec="Φ20",
            material="HRB400E", origin="沙钢", stock_quantity=200,
            cost_price=3520, sale_price=3700, min_sale_price=3580,
            is_available=True,
        ))
        db.add(Inventory(
            category_code="LWG", category_name="螺纹钢", spec="Φ20",
            material="HRB400E", origin="永钢", stock_quantity=150,
            cost_price=3500, sale_price=3680, min_sale_price=3560,
            is_available=True,
        ))
        db.add(Inventory(
            category_code="LWG", category_name="螺纹钢", spec="Φ16",
            material="HRB400E", origin="沙钢", stock_quantity=350,
            cost_price=3550, sale_price=3720, min_sale_price=3600,
            is_available=True,
        ))
        db.add(Inventory(
            category_code="CG", category_name="槽钢", spec="10#",
            material="Q235B", origin="唐山", stock_quantity=90,
            cost_price=3600, sale_price=3850, min_sale_price=3700,
            is_available=True,
        ))

        db.add(Customer(
            name="测试利润客户", customer_type="profit",
            wecom_userid="test_profit", is_active=True,
        ))
        db.add(Customer(
            name="测试价格敏感客户", customer_type="price_sensitive",
            wecom_userid="test_sensitive", is_active=True,
        ))

        await db.commit()
    yield


# ─── Session Tests ─────────────────────────

async def test_session_create_and_retrieve():
    session = await session_service.create_session(channel="h5", customer_id=1)
    assert session.session_id
    assert session.state == SessionState.IDLE

    retrieved = await session_service.get_session(session.session_id)
    assert retrieved is not None
    assert retrieved.session_id == session.session_id


async def test_session_save():
    session = await session_service.create_session(channel="h5")
    session.state = SessionState.COLLECTING
    session.inquiry_items.append(InquiryItem(category="螺纹钢", spec="Φ20"))
    await session_service.save_session(session)

    retrieved = await session_service.get_session(session.session_id)
    assert retrieved.state == SessionState.COLLECTING
    assert len(retrieved.inquiry_items) == 1
    assert retrieved.inquiry_items[0].category == "螺纹钢"


# ─── Category Tests ────────────────────────

async def test_category_lookup():
    async with async_session_factory() as db:
        cat = await category_service.get_category_by_name(db, "螺纹钢")
        assert cat is not None
        assert cat.code == "LWG"

        cat2 = await category_service.get_category_by_name(db, "螺纹")
        assert cat2 is not None
        assert cat2.name == "螺纹钢"


async def test_category_required_fields():
    async with async_session_factory() as db:
        lwg = await category_service.get_category_by_name(db, "螺纹钢")
        fields = category_service.get_required_fields(lwg)
        assert "spec" in fields
        assert "material" in fields
        assert "quantity" in fields
        assert "origin" not in fields
        assert "tolerance" not in fields

        rzjb = await category_service.get_category_by_name(db, "热轧卷板")
        fields2 = category_service.get_required_fields(rzjb)
        assert "origin" in fields2

        cg = await category_service.get_category_by_name(db, "槽钢")
        fields3 = category_service.get_required_fields(cg)
        assert "material" not in fields3


async def test_missing_fields_check():
    async with async_session_factory() as db:
        cat = await category_service.get_category_by_name(db, "螺纹钢")

        item_incomplete = InquiryItem(category="螺纹钢", spec="Φ20")
        missing = category_service.get_missing_fields(cat, item_incomplete)
        assert "quantity" in missing

        item_complete = InquiryItem(category="螺纹钢", spec="Φ20", material="HRB400E", quantity=100)
        missing2 = category_service.get_missing_fields(cat, item_complete)
        assert len(missing2) == 0


# ─── Quote Engine Tests ────────────────────

async def test_quote_exact_match():
    async with async_session_factory() as db:
        item = InquiryItem(category="螺纹钢", spec="Φ20", material="HRB400E", quantity=100)
        result = await quote_engine.match_and_quote(db, item)

        assert len(result.options) > 0
        assert result.options[0].category_name == "螺纹钢"
        assert result.options[0].spec == "Φ20"
        assert result.options[0].unit_price > 0
        assert result.options[0].total_amount > 0


async def test_quote_customer_type_pricing():
    async with async_session_factory() as db:
        item = InquiryItem(category="螺纹钢", spec="Φ20", material="HRB400E", quantity=50)

        from sqlalchemy import select
        profit_cust = (await db.execute(
            select(Customer).where(Customer.customer_type == "profit")
        )).scalar_one()
        sensitive_cust = (await db.execute(
            select(Customer).where(Customer.customer_type == "price_sensitive")
        )).scalar_one()

        result_profit = await quote_engine.match_and_quote(db, item, profit_cust)
        result_sensitive = await quote_engine.match_and_quote(db, item, sensitive_cust)

        if result_profit.options and result_sensitive.options:
            assert result_profit.options[0].unit_price >= result_sensitive.options[0].unit_price


async def test_quote_no_match():
    async with async_session_factory() as db:
        item = InquiryItem(category="不存在的品类", spec="XXX", quantity=10)
        result = await quote_engine.match_and_quote(db, item)
        assert len(result.options) == 0
        assert "暂未找到" in result.message


async def test_quote_volume_discount():
    async with async_session_factory() as db:
        item_small = InquiryItem(category="螺纹钢", spec="Φ20", material="HRB400E", quantity=10)
        item_large = InquiryItem(category="螺纹钢", spec="Φ20", material="HRB400E", quantity=100)

        result_small = await quote_engine.match_and_quote(db, item_small)
        result_large = await quote_engine.match_and_quote(db, item_large)

        if result_small.options and result_large.options:
            assert result_large.options[0].unit_price <= result_small.options[0].unit_price


# ─── Negotiation Tests ─────────────────────

async def test_negotiation_accept():
    async with async_session_factory() as db:
        from sqlalchemy import select
        inv = (await db.execute(
            select(Inventory).where(Inventory.spec == "Φ20").limit(1)
        )).scalar_one()

        option = QuoteOption(
            option_label="A", inventory_id=inv.id,
            category_name="螺纹钢", spec="Φ20", material="HRB400E",
            unit_price=3996.0, quantity=100, total_amount=399600.0,
            is_exact_match=True,
        )

        accepted, price, msg = await quote_engine.adjust_price(
            option, 4000.0, inv, None, 1
        )
        assert accepted is True


async def test_negotiation_too_low():
    async with async_session_factory() as db:
        from sqlalchemy import select
        inv = (await db.execute(
            select(Inventory).where(Inventory.spec == "Φ20").limit(1)
        )).scalar_one()

        option = QuoteOption(
            option_label="A", inventory_id=inv.id,
            category_name="螺纹钢", spec="Φ20", material="HRB400E",
            unit_price=3996.0, quantity=100, total_amount=399600.0,
            is_exact_match=True,
        )

        accepted, price, msg = await quote_engine.adjust_price(
            option, 3000.0, inv, None, 1
        )
        assert accepted is False
        assert "差距较大" in msg


# ─── Inquiry Merge Tests ──────────────────

def test_inquiry_merge():
    from app.services.conversation_engine import conversation_engine

    session = SessionData(session_id="test", state=SessionState.COLLECTING)
    session.inquiry_items = [
        InquiryItem(category="螺纹钢", spec="Φ20", material="HRB400E", quantity=50),
    ]

    new_items = [
        InquiryItem(category="螺纹钢", spec="Φ20", material="HRB400E", quantity=30),
    ]

    conversation_engine._merge_items(session, new_items)
    assert len(session.inquiry_items) == 1
    assert session.inquiry_items[0].quantity == 80


def test_inquiry_merge_different():
    from app.services.conversation_engine import conversation_engine

    session = SessionData(session_id="test", state=SessionState.COLLECTING)
    session.inquiry_items = [
        InquiryItem(category="螺纹钢", spec="Φ20", quantity=50),
    ]

    new_items = [
        InquiryItem(category="螺纹钢", spec="Φ16", quantity=30),
    ]

    conversation_engine._merge_items(session, new_items)
    assert len(session.inquiry_items) == 2


# ─── Schema Tests ──────────────────────────

def test_session_data_serialization():
    session = SessionData(
        session_id="test-123",
        state=SessionState.QUOTING,
        inquiry_items=[InquiryItem(category="螺纹钢", spec="Φ20", quantity=100)],
    )
    json_str = session.model_dump_json()
    restored = SessionData.model_validate_json(json_str)
    assert restored.session_id == "test-123"
    assert restored.state == SessionState.QUOTING
    assert len(restored.inquiry_items) == 1
