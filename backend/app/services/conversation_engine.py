"""对话编排引擎 - 管理多轮对话流程"""

import logging
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.schemas.quote import (
    SessionData, SessionState, InquiryItem, InquiryParseResult,
    BotReply, QuoteResult, IncomingMessage,
)
from app.services.nlp_service import nlp_service
from app.services.asr_service import asr_service
from app.services.session_service import session_service
from app.services.category_service import category_service
from app.services.quote_engine import quote_engine
from app.services.order_service import order_service
from app.models.category import Customer, Inventory

logger = logging.getLogger(__name__)


class ConversationEngine:

    async def handle_message(self, msg: IncomingMessage, db: AsyncSession) -> BotReply:
        """处理入站消息的主入口"""

        session = await session_service.get_session(msg.session_id)
        if session is None:
            session = await session_service.create_session(
                channel=msg.channel.value,
                customer_id=msg.customer_id,
            )
            msg.session_id = session.session_id

        text = msg.content or ""
        if msg.message_type.value == "voice" and msg.voice_data:
            text = await asr_service.transcribe(msg.voice_data, msg.voice_format or "wav")
            if not text:
                return BotReply(
                    session_id=session.session_id,
                    message="抱歉，没有识别到您的语音内容，请重新发送或输入文字。",
                    state=session.state,
                )

        session.conversation_history.append({"role": "user", "content": text})

        customer = await self._get_customer(db, msg.customer_id, msg.wecom_userid)

        reply = await self._route(session, text, customer, db)

        session.conversation_history.append({"role": "assistant", "content": reply.message})
        await session_service.save_session(session)

        return reply

    async def _route(
        self,
        session: SessionData,
        text: str,
        customer: Optional[Customer],
        db: AsyncSession,
    ) -> BotReply:
        """根据会话状态路由到对应处理器"""
        state = session.state

        if state in (SessionState.IDLE, SessionState.COLLECTING):
            return await self._handle_inquiry(session, text, customer, db)
        elif state == SessionState.AWAITING_SUPPLEMENT:
            return await self._handle_supplement(session, text, customer, db)
        elif state in (SessionState.QUOTING, SessionState.NEGOTIATING):
            return await self._handle_post_quote(session, text, customer, db)
        elif state == SessionState.CONFIRMING:
            return await self._handle_confirmation(session, text, customer, db)
        else:
            session.state = SessionState.IDLE
            return await self._handle_inquiry(session, text, customer, db)

    async def _handle_inquiry(
        self,
        session: SessionData,
        text: str,
        customer: Optional[Customer],
        db: AsyncSession,
    ) -> BotReply:
        """处理询价消息"""
        parse_result = await nlp_service.parse_inquiry(text, session.conversation_history)

        if parse_result.is_greeting:
            greeting = "您好！我是钢材报价助手，请告诉我您需要询价的品种、规格、材质和数量，我来为您查询最优报价。"
            return BotReply(session_id=session.session_id, message=greeting, state=session.state)

        if parse_result.is_confirmation and session.quote_results:
            return await self._handle_confirmation(session, text, customer, db)

        if parse_result.is_negotiation and session.quote_results:
            session.state = SessionState.NEGOTIATING
            return await self._handle_negotiation(session, text, parse_result, customer, db)

        if not parse_result.items:
            return BotReply(
                session_id=session.session_id,
                message="请告诉我您需要询价的钢材品种、规格和数量，例如："螺纹钢 Φ20 HRB400E 100吨"。",
                state=session.state,
            )

        self._merge_items(session, parse_result.items)
        session.state = SessionState.COLLECTING

        missing_info = await self._check_all_items(session, db)
        if missing_info:
            session.state = SessionState.AWAITING_SUPPLEMENT
            session.pending_fields = missing_info
            return BotReply(
                session_id=session.session_id,
                message=missing_info["question"],
                state=session.state,
            )

        return await self._generate_quotes(session, customer, db)

    async def _handle_supplement(
        self,
        session: SessionData,
        text: str,
        customer: Optional[Customer],
        db: AsyncSession,
    ) -> BotReply:
        """处理补充信息"""
        pending = session.pending_fields
        item_idx = pending.get("item_index", 0)

        if item_idx >= len(session.inquiry_items):
            session.state = SessionState.COLLECTING
            return await self._handle_inquiry(session, text, customer, db)

        item = session.inquiry_items[item_idx]
        missing = pending.get("fields", [])

        supplement = await nlp_service.parse_supplement(text, item, missing)

        for field, value in supplement.items():
            if value is not None and field in missing:
                setattr(item, field, value)

        session.inquiry_items[item_idx] = item

        remaining_missing = await self._check_all_items(session, db)
        if remaining_missing:
            session.pending_fields = remaining_missing
            return BotReply(
                session_id=session.session_id,
                message=remaining_missing["question"],
                state=SessionState.AWAITING_SUPPLEMENT,
            )

        return await self._generate_quotes(session, customer, db)

    async def _handle_post_quote(
        self,
        session: SessionData,
        text: str,
        customer: Optional[Customer],
        db: AsyncSession,
    ) -> BotReply:
        """报价后处理 - 选择方案、还价、确认"""
        parse_result = await nlp_service.parse_inquiry(text, session.conversation_history)

        if parse_result.is_confirmation:
            return await self._handle_confirmation(session, text, customer, db)

        if parse_result.is_negotiation:
            return await self._handle_negotiation(session, text, parse_result, customer, db)

        choice = text.strip().upper()
        if choice in ("A", "B", "C") and session.quote_results:
            for qr in session.quote_results:
                for opt in qr.options:
                    if opt.option_label == choice:
                        session.selected_options[qr.inquiry_item.category or "default"] = opt.model_dump()
                        session.state = SessionState.CONFIRMING
                        return BotReply(
                            session_id=session.session_id,
                            message=(
                                f"您选择了方案{choice}：\n"
                                f"{opt.category_name} {opt.spec} {opt.material}\n"
                                f"单价 ¥{opt.unit_price}/吨 × {opt.quantity}吨 = ¥{opt.total_amount}\n\n"
                                f"确认下单请回复「确认」或「下单」，如需调整价格请直接告诉我您的期望价格。"
                            ),
                            state=SessionState.CONFIRMING,
                        )

        if parse_result.items:
            self._merge_items(session, parse_result.items)
            session.state = SessionState.COLLECTING
            missing_info = await self._check_all_items(session, db)
            if missing_info:
                session.state = SessionState.AWAITING_SUPPLEMENT
                session.pending_fields = missing_info
                return BotReply(
                    session_id=session.session_id,
                    message=missing_info["question"],
                    state=session.state,
                )
            return await self._generate_quotes(session, customer, db)

        return BotReply(
            session_id=session.session_id,
            message="请选择报价方案（回复 A/B/C），或告诉我您的期望价格，也可以继续询价其他品种。",
            state=session.state,
        )

    async def _handle_negotiation(
        self,
        session: SessionData,
        text: str,
        parse_result: InquiryParseResult,
        customer: Optional[Customer],
        db: AsyncSession,
    ) -> BotReply:
        """还价处理"""
        session.negotiation_round += 1
        target_price = parse_result.negotiation_price

        if target_price is None:
            return BotReply(
                session_id=session.session_id,
                message="请直接告诉我您的期望价格，例如"3500"或"3500一吨"。",
                state=SessionState.NEGOTIATING,
            )

        best_option = None
        for qr in session.quote_results:
            for opt in qr.options:
                if opt.is_exact_match:
                    best_option = opt
                    break
            if best_option:
                break

        if best_option is None and session.quote_results:
            best_option = session.quote_results[0].options[0] if session.quote_results[0].options else None

        if best_option is None:
            return BotReply(
                session_id=session.session_id,
                message="当前没有可议价的方案，请先选择报价方案。",
                state=session.state,
            )

        inv_result = await db.execute(select(Inventory).where(Inventory.id == best_option.inventory_id))
        inv = inv_result.scalar_one_or_none()
        if inv is None:
            return BotReply(
                session_id=session.session_id,
                message="库存信息异常，请重新询价。",
                state=SessionState.IDLE,
            )

        accepted, new_price, reply_msg = await quote_engine.adjust_price(
            best_option, target_price, inv, customer, session.negotiation_round,
        )

        if accepted:
            best_option.unit_price = new_price
            best_option.total_amount = round(new_price * best_option.quantity, 2)
            cat_key = best_option.category_name or "default"
            session.selected_options[cat_key] = best_option.model_dump()
            session.state = SessionState.CONFIRMING
            reply_msg += "\n\n回复「确认」或「下单」即可生成订单。"

        return BotReply(
            session_id=session.session_id,
            message=reply_msg,
            state=session.state,
        )

    async def _handle_confirmation(
        self,
        session: SessionData,
        text: str,
        customer: Optional[Customer],
        db: AsyncSession,
    ) -> BotReply:
        """确认下单"""
        if not session.selected_options:
            if session.quote_results:
                first_option = None
                for qr in session.quote_results:
                    if qr.options:
                        first_option = qr.options[0]
                        break
                if first_option:
                    session.selected_options[first_option.category_name or "default"] = first_option.model_dump()

        if not session.selected_options:
            return BotReply(
                session_id=session.session_id,
                message="请先选择报价方案后再确认下单。",
                state=SessionState.QUOTING,
            )

        try:
            order_result = await order_service.create_order(
                db=db,
                session=session,
                customer=customer,
            )
            session.state = SessionState.COMPLETED

            return BotReply(
                session_id=session.session_id,
                message=(
                    f"🎉 订单已生成！\n\n"
                    f"订单号：{order_result['order_no']}\n"
                    f"订单金额：¥{order_result['total_amount']}\n\n"
                    f"订单链接：{order_result.get('order_url', '生成中...')}\n\n"
                    f"感谢您的采购！如有其他需要请随时联系。"
                ),
                state=SessionState.COMPLETED,
                order_url=order_result.get("order_url"),
                order_no=order_result["order_no"],
            )
        except Exception as e:
            logger.error(f"下单失败: {e}")
            return BotReply(
                session_id=session.session_id,
                message=f"抱歉，下单过程出现异常：{str(e)}。请稍后重试或联系客服。",
                state=session.state,
            )

    def _merge_items(self, session: SessionData, new_items: list[InquiryItem]):
        """合并同品类同规格的询价项"""
        for new_item in new_items:
            merged = False
            for i, existing in enumerate(session.inquiry_items):
                if (
                    existing.category == new_item.category
                    and existing.spec == new_item.spec
                    and (existing.material == new_item.material or not new_item.material)
                ):
                    if new_item.quantity and existing.quantity:
                        existing.quantity += new_item.quantity
                    elif new_item.quantity:
                        existing.quantity = new_item.quantity

                    for field in ("material", "origin", "tolerance"):
                        new_val = getattr(new_item, field)
                        if new_val and not getattr(existing, field):
                            setattr(existing, field, new_val)

                    session.inquiry_items[i] = existing
                    merged = True
                    break

            if not merged:
                session.inquiry_items.append(new_item)

    async def _check_all_items(self, session: SessionData, db: AsyncSession) -> Optional[dict]:
        """检查所有询价项是否信息完整，返回第一个缺失项"""
        for i, item in enumerate(session.inquiry_items):
            if not item.category:
                return {
                    "item_index": i,
                    "fields": ["category"],
                    "question": "请告诉我您要询价的钢材品种是什么？（如螺纹钢、热轧卷板等）",
                }

            category = await category_service.get_category_by_name(db, item.category)
            if category is None:
                return {
                    "item_index": i,
                    "fields": ["category"],
                    "question": f""{item.category}"暂不在我们的品类库中，请确认品种名称或联系客服添加。",
                }

            if category.default_material and not item.material:
                item.material = category.default_material
            if category.default_origin and not item.origin:
                item.origin = category.default_origin

            missing = category_service.get_missing_fields(category, item)
            if missing:
                question = category_service.build_supplement_question(category, missing)
                return {
                    "item_index": i,
                    "fields": missing,
                    "question": question,
                }

        return None

    async def _generate_quotes(
        self,
        session: SessionData,
        customer: Optional[Customer],
        db: AsyncSession,
    ) -> BotReply:
        """为所有询价项生成报价"""
        session.quote_results = []
        messages = []

        for item in session.inquiry_items:
            result = await quote_engine.match_and_quote(db, item, customer)
            session.quote_results.append(result)
            messages.append(result.message)

        session.state = SessionState.QUOTING

        full_message = "\n\n---\n\n".join(messages)
        return BotReply(
            session_id=session.session_id,
            message=full_message,
            quote_results=session.quote_results,
            state=SessionState.QUOTING,
        )

    async def _get_customer(
        self,
        db: AsyncSession,
        customer_id: Optional[int],
        wecom_userid: Optional[str],
    ) -> Optional[Customer]:
        if customer_id:
            result = await db.execute(select(Customer).where(Customer.id == customer_id))
            return result.scalar_one_or_none()
        if wecom_userid:
            result = await db.execute(select(Customer).where(Customer.wecom_userid == wecom_userid))
            return result.scalar_one_or_none()
        return None


conversation_engine = ConversationEngine()
