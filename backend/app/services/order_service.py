"""
订单服务
处理下单、调用外部系统API、发送通知
"""
import uuid
from datetime import datetime
from typing import Optional, Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from loguru import logger
import httpx

from app.models.models import Order, OrderStatus, QuoteSession, Customer
from app.core.config import settings


async def create_order_from_session(
    db: AsyncSession,
    session: QuoteSession,
    option_idx: int = 0,
) -> Order:
    """从报价会话创建订单"""
    quote_result = session.quote_result
    if not quote_result or "options" not in quote_result:
        raise ValueError("没有有效的报价信息")

    options = quote_result["options"]
    if option_idx >= len(options):
        option_idx = 0
    chosen = options[option_idx]

    order_no = _generate_order_no()

    order = Order(
        order_no=order_no,
        session_id=session.id,
        customer_id=session.customer_id or 0,
        items=chosen.get("items", []),
        total_amount=chosen.get("total_amount", 0),
        total_weight=chosen.get("total_weight", 0),
        status=OrderStatus.PENDING,
    )
    db.add(order)
    await db.flush()

    external_result = await _submit_to_external_system(order)
    if external_result:
        order.external_order_id = external_result.get("order_id")
        order.external_order_url = external_result.get("order_url")
        order.status = OrderStatus.SUBMITTED
    else:
        order.status = OrderStatus.CONFIRMED

    if session.customer_id:
        await _update_customer_stats(db, session.customer_id, order)

    await _send_notifications(db, session, order)

    await db.flush()
    return order


async def _submit_to_external_system(order: Order) -> Optional[Dict[str, Any]]:
    """提交订单到外部ERP/订单系统"""
    if not settings.ORDER_SYSTEM_API_URL:
        logger.info(f"外部订单系统未配置，订单 {order.order_no} 仅在本地保存")
        return {
            "order_id": f"LOCAL-{order.order_no}",
            "order_url": f"/orders/{order.order_no}",
        }

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{settings.ORDER_SYSTEM_API_URL}/api/orders",
                headers={
                    "Authorization": f"Bearer {settings.ORDER_SYSTEM_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={
                    "order_no": order.order_no,
                    "items": order.items,
                    "total_amount": order.total_amount,
                    "total_weight": order.total_weight,
                    "customer_id": order.customer_id,
                },
            )
            if response.status_code == 200:
                return response.json()
            else:
                logger.error(f"外部系统下单失败: {response.status_code} {response.text}")
                return None
    except Exception as e:
        logger.error(f"调用外部订单系统异常: {e}")
        return None


async def _update_customer_stats(
    db: AsyncSession, customer_id: int, order: Order
):
    """更新客户统计信息"""
    result = await db.execute(
        select(Customer).where(Customer.id == customer_id)
    )
    customer = result.scalar_one_or_none()
    if customer:
        customer.total_orders = (customer.total_orders or 0) + 1
        customer.total_amount = (customer.total_amount or 0) + order.total_amount
        customer.avg_order_amount = customer.total_amount / max(customer.total_orders, 1)
        customer.last_order_at = datetime.utcnow()


async def _send_notifications(
    db: AsyncSession, session: QuoteSession, order: Order
):
    """发送订单通知（企业微信 + 短信）"""
    order_url = order.external_order_url or f"/orders/{order.order_no}"

    if session.channel == "wecom" and session.customer_id:
        await _send_wecom_notification(db, session, order, order_url)

    if session.customer_id:
        await _send_sms_notification(db, session.customer_id, order, order_url)


async def _send_wecom_notification(
    db: AsyncSession, session: QuoteSession, order: Order, order_url: str
):
    """通过企业微信发送订单通知"""
    if not settings.WECOM_CORP_ID:
        logger.info("企业微信未配置，跳过通知")
        return

    try:
        result = await db.execute(
            select(Customer).where(Customer.id == session.customer_id)
        )
        customer = result.scalar_one_or_none()
        if not customer or not customer.wecom_userid:
            return

        access_token = await _get_wecom_token()
        message = {
            "touser": customer.wecom_userid,
            "msgtype": "textcard",
            "agentid": int(settings.WECOM_AGENT_ID) if settings.WECOM_AGENT_ID else 0,
            "textcard": {
                "title": "订单确认通知",
                "description": (
                    f"<div>订单号：{order.order_no}</div>"
                    f"<div>金额：¥{order.total_amount:,.2f}</div>"
                    f"<div>重量：{order.total_weight:.2f}吨</div>"
                ),
                "url": order_url,
                "btntxt": "查看订单",
            },
        }

        async with httpx.AsyncClient() as client:
            await client.post(
                f"https://qyapi.weixin.qq.com/cgi-bin/message/send?access_token={access_token}",
                json=message,
            )
    except Exception as e:
        logger.error(f"企业微信通知发送失败: {e}")


async def _send_sms_notification(
    db: AsyncSession, customer_id: int, order: Order, order_url: str
):
    """通过短信发送订单通知"""
    if not settings.SMS_API_KEY:
        logger.info("短信服务未配置，跳过通知")
        return

    try:
        result = await db.execute(
            select(Customer).where(Customer.id == customer_id)
        )
        customer = result.scalar_one_or_none()
        if not customer or not customer.phone:
            return

        async with httpx.AsyncClient() as client:
            await client.post(
                settings.SMS_API_URL,
                json={
                    "apikey": settings.SMS_API_KEY,
                    "phone": customer.phone,
                    "sign_name": settings.SMS_SIGN_NAME,
                    "template_id": settings.SMS_TEMPLATE_ID,
                    "params": {
                        "order_no": order.order_no,
                        "amount": f"{order.total_amount:,.2f}",
                        "url": order_url,
                    },
                },
            )
    except Exception as e:
        logger.error(f"短信通知发送失败: {e}")


async def _get_wecom_token() -> str:
    async with httpx.AsyncClient() as client:
        resp = await client.get(
            "https://qyapi.weixin.qq.com/cgi-bin/gettoken",
            params={
                "corpid": settings.WECOM_CORP_ID,
                "corpsecret": settings.WECOM_SECRET,
            },
        )
        return resp.json().get("access_token", "")


def _generate_order_no() -> str:
    now = datetime.utcnow()
    prefix = now.strftime("ST%Y%m%d%H%M%S")
    suffix = uuid.uuid4().hex[:6].upper()
    return f"{prefix}{suffix}"
