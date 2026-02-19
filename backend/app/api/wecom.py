"""企业微信回调接口"""

import base64
import logging
from fastapi import APIRouter, Request, Query, Depends
from fastapi.responses import PlainTextResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.database import get_db
from app.schemas.quote import IncomingMessage, ChannelType, MessageType
from app.services.wecom_service import wecom_crypto
from app.services.conversation_engine import conversation_engine
from app.services.order_service import notification_service
from app.services.session_service import session_service

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/wecom", tags=["wecom"])

_wecom_sessions: dict[str, str] = {}


@router.get("/callback")
async def verify_callback(
    msg_signature: str = Query(...),
    timestamp: str = Query(...),
    nonce: str = Query(...),
    echostr: str = Query(...),
):
    """企业微信URL验证回调"""
    result = wecom_crypto.verify_url(msg_signature, timestamp, nonce, echostr)
    if result is None:
        return PlainTextResponse("验证失败", status_code=403)
    return PlainTextResponse(result)


@router.post("/callback")
async def receive_callback(
    request: Request,
    msg_signature: str = Query(...),
    timestamp: str = Query(...),
    nonce: str = Query(...),
    db: AsyncSession = Depends(get_db),
):
    """接收企业微信消息"""
    body = await request.body()
    xml_data = body.decode("utf-8")

    msg = wecom_crypto.decrypt_message(msg_signature, timestamp, nonce, xml_data)
    if msg is None:
        return PlainTextResponse("解密失败", status_code=400)

    from_user = msg.get("from_user", "")
    msg_type = msg.get("msg_type", "")

    session_id = _wecom_sessions.get(from_user)
    if not session_id:
        session = await session_service.create_session(channel="wecom")
        session_id = session.session_id
        _wecom_sessions[from_user] = session_id

    incoming = IncomingMessage(
        session_id=session_id,
        channel=ChannelType.WECOM,
        wecom_userid=from_user,
    )

    if msg_type == "text":
        incoming.message_type = MessageType.TEXT
        incoming.content = msg.get("content", "")
    elif msg_type == "voice":
        incoming.message_type = MessageType.VOICE
        media_id = msg.get("media_id", "")
        media_bytes = await wecom_crypto.download_media(media_id)
        if media_bytes:
            incoming.voice_data = base64.b64encode(media_bytes).decode("utf-8")
            incoming.voice_format = msg.get("format", "amr")
        else:
            incoming.message_type = MessageType.TEXT
            incoming.content = msg.get("content", "")
    else:
        return PlainTextResponse("success")

    reply = await conversation_engine.handle_message(incoming, db)

    await notification_service.send_wecom_message(from_user, reply.message)

    if reply.order_url:
        await notification_service.send_wecom_message(
            from_user,
            f"订单链接：{reply.order_url}",
        )

    return PlainTextResponse("success")
