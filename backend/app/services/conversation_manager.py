"""
多轮对话管理器
负责管理询价会话的状态流转和信息补全
"""
import uuid
import json
from datetime import datetime, timedelta
from typing import Optional, Dict, List, Any
from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.models.models import QuoteSession, SessionStatus, Customer
from app.schemas.schemas import (
    MessageInput, BotResponse, InquiryItem, InquiryParseResult,
)
from app.services.nlp_parser import parse_inquiry_with_llm, parse_inquiry_with_rules
from app.services.voice_service import transcribe_voice
from app.services.category_service import (
    get_category_by_name, get_missing_fields_description, FIELD_LABELS,
)
from app.services.pricing_engine import generate_quote_options
from app.services.order_service import create_order_from_session


class ConversationManager:
    """多轮对话管理器"""

    async def handle_message(self, db: AsyncSession, msg: MessageInput) -> BotResponse:
        """处理用户消息的主入口"""
        text = msg.content

        if msg.message_type == "voice" and msg.voice_data:
            text = await transcribe_voice(msg.voice_data, msg.channel)
            if not text:
                return BotResponse(
                    session_id=msg.session_id or "",
                    status="error",
                    message="抱歉，语音识别失败，请重新发送或用文字输入。",
                )

        if not text or not text.strip():
            return BotResponse(
                session_id=msg.session_id or "",
                status="error",
                message="没有收到有效的消息内容，请重新发送。",
            )

        session = None
        if msg.session_id:
            session = await self._get_session(db, msg.session_id)

        if session is None:
            session = await self._create_session(db, msg)

        msg_record = {
            "role": "user",
            "content": text,
            "type": msg.message_type,
            "time": datetime.utcnow().isoformat(),
        }
        messages = session.messages or []
        messages.append(msg_record)
        session.messages = messages

        if session.status == SessionStatus.COLLECTING:
            response = await self._handle_collecting(db, session, text)
        elif session.status == SessionStatus.CONFIRMING:
            response = await self._handle_confirming(db, session, text)
        elif session.status == SessionStatus.QUOTING:
            response = await self._handle_quoting(db, session, text)
        elif session.status == SessionStatus.NEGOTIATING:
            response = await self._handle_negotiating(db, session, text)
        elif session.status == SessionStatus.ORDERING:
            response = await self._handle_ordering(db, session, text)
        else:
            session = await self._create_session(db, msg)
            response = await self._handle_collecting(db, session, text)

        bot_msg = {
            "role": "bot",
            "content": response.message,
            "time": datetime.utcnow().isoformat(),
        }
        messages = session.messages or []
        messages.append(bot_msg)
        session.messages = messages
        session.updated_at = datetime.utcnow()
        await db.commit()

        return response

    async def _handle_collecting(
        self, db: AsyncSession, session: QuoteSession, text: str
    ) -> BotResponse:
        """收集询价信息阶段"""
        parse_result = await parse_inquiry_with_llm(text)

        existing_items = session.inquiry_items or []
        existing_objs = [InquiryItem(**it) if isinstance(it, dict) else it for it in existing_items]

        if parse_result.items:
            merged_items = self._merge_items(existing_items, parse_result.items)
            session.inquiry_items = [item.model_dump() for item in merged_items]
        elif existing_objs:
            # 没有解析出新商品，尝试将文本信息补充到已有商品上
            merged_items = self._supplement_existing_items(existing_objs, text)
            session.inquiry_items = [item.model_dump() for item in merged_items]
        else:
            merged_items = []

        if not merged_items:
            return BotResponse(
                session_id=session.session_id,
                status="collecting",
                message=(
                    "您好！我是钢铁报价助手。请告诉我您需要什么商品？\n"
                    "例如：\"螺纹钢Φ20 HRB400E 沙钢 50吨\"\n"
                    "您可以一次询多种商品，我会自动为您整理。"
                ),
                suggestions=["螺纹钢", "热轧卷板", "H型钢", "中厚板"],
            )

        all_missing = {}
        for i, item in enumerate(merged_items):
            if item.category:
                cat = await get_category_by_name(db, item.category)
                if cat:
                    item_dict = item.model_dump()
                    missing = get_missing_fields_description(cat, item_dict)
                    if missing:
                        all_missing[f"item_{i}"] = missing

        if all_missing:
            session.status = SessionStatus.COLLECTING
            session.missing_fields = {
                k: [m["field"] for m in v] for k, v in all_missing.items()
            }
            message = self._build_missing_fields_message(merged_items, all_missing)
            return BotResponse(
                session_id=session.session_id,
                status="collecting",
                message=message,
                data={"items": [it.model_dump() for it in merged_items],
                      "missing": all_missing},
            )

        session.status = SessionStatus.CONFIRMING
        message = self._build_confirmation_message(merged_items)
        return BotResponse(
            session_id=session.session_id,
            status="confirming",
            message=message,
            data={"items": [it.model_dump() for it in merged_items]},
            suggestions=["确认", "修改", "继续添加"],
        )

    async def _handle_confirming(
        self, db: AsyncSession, session: QuoteSession, text: str
    ) -> BotResponse:
        """确认信息阶段"""
        text_lower = text.strip().lower()

        if any(kw in text_lower for kw in ["确认", "没问题", "对的", "是的", "ok", "好的", "可以", "确定"]):
            session.status = SessionStatus.QUOTING
            return await self._generate_quotes(db, session)

        if any(kw in text_lower for kw in ["修改", "改一下", "不对", "错了"]):
            session.status = SessionStatus.COLLECTING
            session.inquiry_items = []
            session.missing_fields = None
            return BotResponse(
                session_id=session.session_id,
                status="collecting",
                message="好的，请重新告诉我您需要的商品信息。",
            )

        if any(kw in text_lower for kw in ["添加", "加上", "还要", "另外", "再来"]):
            session.status = SessionStatus.COLLECTING
            return await self._handle_collecting(db, session, text)

        parse_result = await parse_inquiry_with_llm(text)
        if parse_result.items:
            session.status = SessionStatus.COLLECTING
            return await self._handle_collecting(db, session, text)

        return BotResponse(
            session_id=session.session_id,
            status="confirming",
            message="请确认以上询价信息是否正确？回复\"确认\"开始报价，\"修改\"重新输入，或直接告诉我要添加的商品。",
            suggestions=["确认", "修改", "继续添加"],
        )

    async def _handle_quoting(
        self, db: AsyncSession, session: QuoteSession, text: str
    ) -> BotResponse:
        """报价阶段 - 生成报价后等待客户反馈"""
        text_lower = text.strip().lower()

        if any(kw in text_lower for kw in [
            "可以", "行", "好的", "下单", "就这个", "要了", "成交", "ok", "确认下单",
            "方案一", "方案二", "方案三", "选1", "选2", "选3", "第一个", "第二个", "第三个",
        ]):
            option_idx = self._extract_option_choice(text_lower)
            session.status = SessionStatus.ORDERING
            return await self._process_order(db, session, option_idx)

        if any(kw in text_lower for kw in [
            "便宜", "少一点", "优惠", "再低", "降价", "还价", "贵了", "太贵",
        ]):
            session.status = SessionStatus.NEGOTIATING
            return await self._handle_negotiating(db, session, text)

        target_price = self._extract_price(text)
        if target_price:
            session.status = SessionStatus.NEGOTIATING
            return await self._handle_negotiating(db, session, text)

        return BotResponse(
            session_id=session.session_id,
            status="quoting",
            message="请问您觉得哪个方案合适？可以直接选择方案下单，也可以告诉我您的目标价格。",
            suggestions=["方案一下单", "方案二下单", "我想还个价"],
        )

    async def _handle_negotiating(
        self, db: AsyncSession, session: QuoteSession, text: str
    ) -> BotResponse:
        """还价谈判阶段"""
        from app.services.pricing_engine import handle_negotiation
        from app.core.config import settings

        round_num = (session.negotiation_round or 0) + 1
        session.negotiation_round = round_num

        history = session.negotiation_history or []
        history.append({"round": round_num, "customer_message": text, "time": datetime.utcnow().isoformat()})

        text_lower = text.strip().lower()
        if any(kw in text_lower for kw in [
            "可以", "行", "好的", "下单", "就这样", "成交", "ok", "确认",
        ]):
            session.negotiation_history = history
            session.status = SessionStatus.ORDERING
            return await self._process_order(db, session, option_idx=0)

        target_price = self._extract_price(text)
        quote_result = session.quote_result
        items = session.inquiry_items or []

        nego_result = await handle_negotiation(
            db=db,
            items=items,
            current_quote=quote_result,
            target_price=target_price,
            round_num=round_num,
            max_rounds=settings.NEGOTIATION_MAX_ROUNDS,
            customer_id=session.customer_id,
        )

        history[-1]["bot_response"] = nego_result["message"]
        history[-1]["adjusted_quote"] = nego_result.get("adjusted_quote")
        session.negotiation_history = history

        if nego_result.get("adjusted_quote"):
            session.quote_result = nego_result["adjusted_quote"]

        if nego_result.get("final"):
            return BotResponse(
                session_id=session.session_id,
                status="negotiating",
                message=nego_result["message"],
                data=nego_result.get("adjusted_quote"),
                suggestions=["接受下单", "再考虑下"],
            )

        if round_num >= settings.NEGOTIATION_MAX_ROUNDS:
            return BotResponse(
                session_id=session.session_id,
                status="negotiating",
                message=(
                    f"{nego_result['message']}\n\n"
                    "这已经是我们能给到的最优价格了，请问是否确认下单？"
                ),
                data=nego_result.get("adjusted_quote"),
                suggestions=["确认下单", "暂时不要了"],
            )

        return BotResponse(
            session_id=session.session_id,
            status="negotiating",
            message=nego_result["message"],
            data=nego_result.get("adjusted_quote"),
            suggestions=["可以，下单", f"能不能再便宜点"],
        )

    async def _handle_ordering(
        self, db: AsyncSession, session: QuoteSession, text: str
    ) -> BotResponse:
        """下单阶段"""
        text_lower = text.strip().lower()

        if any(kw in text_lower for kw in ["取消", "不要了", "算了"]):
            session.status = SessionStatus.CANCELLED
            return BotResponse(
                session_id=session.session_id,
                status="cancelled",
                message="好的，本次询价已取消。如需再次询价，随时联系我。",
            )

        return await self._process_order(db, session, option_idx=0)

    async def _generate_quotes(
        self, db: AsyncSession, session: QuoteSession
    ) -> BotResponse:
        """生成报价方案"""
        items = [InquiryItem(**it) for it in (session.inquiry_items or [])]

        quote_options = await generate_quote_options(
            db=db,
            items=items,
            customer_id=session.customer_id,
        )

        if not quote_options:
            session.status = SessionStatus.COLLECTING
            return BotResponse(
                session_id=session.session_id,
                status="no_stock",
                message="抱歉，您询价的商品暂时没有匹配的库存。请调整规格或品类后重新询价。",
                suggestions=["重新询价"],
            )

        session.quote_result = {
            "options": [opt.model_dump() for opt in quote_options],
            "generated_at": datetime.utcnow().isoformat(),
        }

        message = self._build_quote_message(quote_options)
        return BotResponse(
            session_id=session.session_id,
            status="quoting",
            message=message,
            data={"options": [opt.model_dump() for opt in quote_options]},
            suggestions=["方案一下单", "方案二下单", "方案三下单", "想还个价"],
        )

    async def _process_order(
        self, db: AsyncSession, session: QuoteSession, option_idx: int = 0
    ) -> BotResponse:
        """处理下单"""
        try:
            order = await create_order_from_session(db, session, option_idx)
            session.status = SessionStatus.COMPLETED

            order_url = order.external_order_url or f"/orders/{order.order_no}"
            message = (
                f"下单成功！\n\n"
                f"订单号：{order.order_no}\n"
                f"订单金额：¥{order.total_amount:,.2f}\n"
                f"总重量：{order.total_weight:.2f}吨\n\n"
                f"订单链接：{order_url}\n\n"
                f"我们会尽快为您安排发货，如有疑问随时联系。"
            )

            return BotResponse(
                session_id=session.session_id,
                status="completed",
                message=message,
                data={"order_no": order.order_no, "order_url": order_url},
            )
        except Exception as e:
            logger.error(f"下单失败: {e}")
            return BotResponse(
                session_id=session.session_id,
                status="error",
                message=f"下单过程中出现错误：{str(e)}。请联系客服处理。",
            )

    # ============ 辅助方法 ============

    def _supplement_existing_items(
        self, existing: List[InquiryItem], text: str
    ) -> List[InquiryItem]:
        """将补充信息合并到已有询价项中（用户回复的补充信息可能不含品类）"""
        from app.services.nlp_parser import (
            _extract_material, _extract_origin, _extract_quantity_weight,
            _extract_tolerance, _extract_unit_weight, _extract_specification,
        )
        text_lower = text.lower()

        material = _extract_material(text_lower)
        origin = _extract_origin(text)
        qty, weight = _extract_quantity_weight(text)
        tolerance = _extract_tolerance(text)
        unit_weight = _extract_unit_weight(text)

        for item in existing:
            spec = _extract_specification(text, item.category)
            if spec and not item.specification:
                item.specification = spec
            if material and not item.material:
                item.material = material
            if origin and not item.origin:
                item.origin = origin
            if qty and not item.quantity:
                item.quantity = qty
            if weight and not item.weight:
                item.weight = weight
            if tolerance and not item.tolerance:
                item.tolerance = tolerance
            if unit_weight and not item.unit_weight:
                item.unit_weight = unit_weight

        return existing

    def _merge_items(
        self, existing: List[dict], new_items: List[InquiryItem]
    ) -> List[InquiryItem]:
        """合并已有的询价项和新解析出的询价项"""
        all_items = [InquiryItem(**it) if isinstance(it, dict) else it for it in existing]
        all_items.extend(new_items)

        merged = {}
        for item in all_items:
            key = (item.category, item.specification, item.material)
            if key in merged:
                ex = merged[key]
                if item.quantity:
                    ex.quantity = (ex.quantity or 0) + item.quantity
                if item.weight:
                    ex.weight = (ex.weight or 0) + item.weight
                if item.origin and not ex.origin:
                    ex.origin = item.origin
                if item.tolerance and not ex.tolerance:
                    ex.tolerance = item.tolerance
                if item.unit_weight and not ex.unit_weight:
                    ex.unit_weight = item.unit_weight
            else:
                merged[key] = item.model_copy()

        return list(merged.values())

    def _build_missing_fields_message(
        self, items: List[InquiryItem], all_missing: Dict
    ) -> str:
        """构建缺失信息提示消息"""
        lines = ["我已记录您的询价信息，但还需要补充以下信息：\n"]
        for key, missing_list in all_missing.items():
            idx = int(key.split("_")[1])
            if idx < len(items):
                item = items[idx]
                item_desc = f"{item.category or '未知品类'}"
                if item.specification:
                    item_desc += f" {item.specification}"
                lines.append(f"【{item_desc}】")
                for m in missing_list:
                    lines.append(f"  - {m['label']}：{m['hint']}")
                lines.append("")

        lines.append("请补充以上信息，或者直接发送完整的询价描述。")
        return "\n".join(lines)

    def _build_confirmation_message(self, items: List[InquiryItem]) -> str:
        """构建确认信息消息"""
        lines = ["📋 您的询价信息如下：\n"]
        for i, item in enumerate(items, 1):
            lines.append(f"商品{i}：{item.category or ''}")
            if item.specification:
                lines.append(f"  规格：{item.specification}")
            if item.material:
                lines.append(f"  材质：{item.material}")
            if item.origin:
                lines.append(f"  产地：{item.origin}")
            if item.tolerance:
                lines.append(f"  负差：{item.tolerance}")
            if item.unit_weight:
                lines.append(f"  单重：{item.unit_weight}kg")
            if item.quantity:
                lines.append(f"  数量：{item.quantity}")
            if item.weight:
                lines.append(f"  重量：{item.weight}吨")
            lines.append("")

        lines.append('请确认是否正确？回复"确认"开始报价，或告诉我需要修改的内容。')
        return "\n".join(lines)

    def _build_quote_message(self, options) -> str:
        """构建报价消息"""
        lines = ["为您生成了以下报价方案：\n"]

        option_names = ["一", "二", "三"]
        for i, opt in enumerate(options):
            name = option_names[i] if i < len(option_names) else str(i + 1)
            rec = " ⭐推荐" if opt.is_recommended else ""
            lines.append(f"═══ 方案{name}{rec} ═══")
            lines.append(f"📌 {opt.option_name}")
            lines.append(f"   {opt.option_desc}\n")

            for item in opt.items:
                lines.append(f"  • {item.category} {item.specification}")
                if item.material:
                    lines.append(f"    材质：{item.material}")
                if item.origin:
                    lines.append(f"    产地：{item.origin}")
                price_str = f"    单价：¥{item.unit_price:,.0f}/吨"
                if item.weight:
                    price_str += f"  {item.weight:.2f}吨"
                elif item.quantity:
                    price_str += f"  {item.quantity:.0f}件"
                lines.append(price_str)
                lines.append(f"    小计：¥{item.total_price:,.2f}")
                if item.remark:
                    lines.append(f"    备注：{item.remark}")
                lines.append("")

            lines.append(f"  💰 合计：¥{opt.total_amount:,.2f}")
            lines.append(f"  📦 总重：{opt.total_weight:.2f}吨")
            lines.append("")

        lines.append("请选择方案下单，或告诉我您的目标价格，我们可以商量。")
        return "\n".join(lines)

    def _extract_option_choice(self, text: str) -> int:
        """从文本中提取用户选择的方案"""
        mapping = {
            "方案一": 0, "方案1": 0, "第一": 0, "选1": 0, "1": 0,
            "方案二": 1, "方案2": 1, "第二": 1, "选2": 1, "2": 1,
            "方案三": 2, "方案3": 2, "第三": 2, "选3": 2, "3": 2,
        }
        for kw, idx in mapping.items():
            if kw in text:
                return idx
        return 0

    def _extract_price(self, text: str) -> Optional[float]:
        """从文本中提取目标价格"""
        import re
        patterns = [
            r'(\d+(?:\.\d+)?)\s*(?:元|块|¥)',
            r'(?:降到|降至|到|给)\s*(\d{3,5}(?:\.\d+)?)',
            r'(?:便宜|优惠|减)\s*(\d+(?:\.\d+)?)\s*(?:元|块)?',
        ]
        for pattern in patterns:
            match = re.search(pattern, text)
            if match:
                return float(match.group(1))
        return None

    async def _get_session(self, db: AsyncSession, session_id: str) -> Optional[QuoteSession]:
        result = await db.execute(
            select(QuoteSession).where(QuoteSession.session_id == session_id)
        )
        return result.scalar_one_or_none()

    async def _create_session(self, db: AsyncSession, msg: MessageInput) -> QuoteSession:
        session_id = msg.session_id or str(uuid.uuid4())
        customer_id = msg.customer_id

        if not customer_id and msg.wecom_userid:
            result = await db.execute(
                select(Customer).where(Customer.wecom_userid == msg.wecom_userid)
            )
            customer = result.scalar_one_or_none()
            if customer:
                customer_id = customer.id

        session = QuoteSession(
            session_id=session_id,
            customer_id=customer_id,
            channel=msg.channel,
            status=SessionStatus.COLLECTING,
            inquiry_items=[],
            messages=[],
            expired_at=datetime.utcnow() + timedelta(hours=24),
        )
        db.add(session)
        await db.flush()
        return session


conversation_manager = ConversationManager()
