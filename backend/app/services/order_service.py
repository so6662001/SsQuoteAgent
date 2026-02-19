"""订单服务 - 创建订单并对接外部系统"""

import logging
import uuid
from datetime import datetime
from typing import Optional

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.category import Order, OrderItem, Customer, Inventory
from app.schemas.quote import SessionData, QuoteOption
from app.core.config import settings

logger = logging.getLogger(__name__)


class OrderService:

    async def create_order(
        self,
        db: AsyncSession,
        session: SessionData,
        customer: Optional[Customer] = None,
    ) -> dict:
        """创建订单，写入本地DB并调用外部系统API"""

        order_no = f"QO{datetime.now().strftime('%Y%m%d%H%M%S')}{uuid.uuid4().hex[:6].upper()}"
        now = datetime.now().isoformat()

        total_amount = 0.0
        items_data = []

        for key, opt_dict in session.selected_options.items():
            opt = QuoteOption(**opt_dict)
            total_amount += opt.total_amount
            items_data.append(opt)

        order = Order(
            order_no=order_no,
            customer_id=session.customer_id or 0,
            session_id=session.session_id,
            total_amount=round(total_amount, 2),
            status="confirmed",
            created_at=now,
            updated_at=now,
        )
        db.add(order)
        await db.flush()

        for opt in items_data:
            order_item = OrderItem(
                order_id=order.id,
                inventory_id=opt.inventory_id,
                category_name=opt.category_name,
                spec=opt.spec,
                material=opt.material,
                origin=opt.origin,
                tolerance=opt.tolerance,
                quantity=opt.quantity,
                unit_price=opt.unit_price,
                amount=opt.total_amount,
                is_recommended=not opt.is_exact_match,
            )
            db.add(order_item)

        await db.commit()

        external_result = await self._submit_to_external_system(order, items_data, customer)

        if external_result:
            order.external_order_id = external_result.get("external_id", "")
            order.external_order_url = external_result.get("order_url", "")
            order.status = "submitted"
            order.updated_at = datetime.now().isoformat()
            await db.commit()

        return {
            "order_no": order_no,
            "order_id": order.id,
            "total_amount": order.total_amount,
            "order_url": order.external_order_url or f"/orders/{order_no}",
            "status": order.status,
        }

    async def _submit_to_external_system(
        self,
        order: Order,
        items: list[QuoteOption],
        customer: Optional[Customer],
    ) -> Optional[dict]:
        """提交到外部ERP/下单系统"""
        if not settings.ORDER_API_BASE_URL or not settings.ORDER_API_KEY:
            logger.info("外部订单系统未配置，跳过提交")
            return None

        payload = {
            "order_no": order.order_no,
            "customer_id": order.customer_id,
            "customer_name": customer.name if customer else "",
            "total_amount": order.total_amount,
            "items": [
                {
                    "category": item.category_name,
                    "spec": item.spec,
                    "material": item.material,
                    "origin": item.origin,
                    "quantity": item.quantity,
                    "unit_price": item.unit_price,
                    "amount": item.total_amount,
                }
                for item in items
            ],
        }

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(
                    f"{settings.ORDER_API_BASE_URL}/orders",
                    json=payload,
                    headers={"Authorization": f"Bearer {settings.ORDER_API_KEY}"},
                )
                resp.raise_for_status()
                return resp.json()
        except Exception as e:
            logger.error(f"提交外部系统失败: {e}")
            return None


class NotificationService:
    """通知服务 - 发送订单链接"""

    async def send_wecom_message(self, wecom_userid: str, message: str):
        """通过企业微信发送消息"""
        if not settings.WECOM_CORP_ID or not settings.WECOM_SECRET:
            logger.warning("企业微信未配置")
            return

        try:
            access_token = await self._get_wecom_token()
            async with httpx.AsyncClient(timeout=10.0) as client:
                await client.post(
                    f"https://qyapi.weixin.qq.com/cgi-bin/message/send?access_token={access_token}",
                    json={
                        "touser": wecom_userid,
                        "msgtype": "text",
                        "agentid": int(settings.WECOM_AGENT_ID),
                        "text": {"content": message},
                    },
                )
        except Exception as e:
            logger.error(f"发送企业微信消息失败: {e}")

    async def send_sms(self, phone: str, template_params: list[str]):
        """发送短信通知"""
        logger.info(f"发送短信到 {phone}: {template_params}")

    async def _get_wecom_token(self) -> str:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                "https://qyapi.weixin.qq.com/cgi-bin/gettoken",
                params={
                    "corpid": settings.WECOM_CORP_ID,
                    "corpsecret": settings.WECOM_SECRET,
                },
            )
            data = resp.json()
            return data.get("access_token", "")


order_service = OrderService()
notification_service = NotificationService()
