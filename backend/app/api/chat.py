"""聊天/询价 API - H5页面和通用接口"""

import logging
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.database import get_db
from app.schemas.quote import IncomingMessage, BotReply, ChannelType, MessageType
from app.services.conversation_engine import conversation_engine
from app.services.session_service import session_service

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/chat", tags=["chat"])


@router.post("/send", response_model=BotReply)
async def send_message(msg: IncomingMessage, db: AsyncSession = Depends(get_db)):
    """发送消息（文本或语音）给报价机器人"""
    if not msg.session_id:
        session = await session_service.create_session(
            channel=msg.channel.value,
            customer_id=msg.customer_id,
        )
        msg.session_id = session.session_id

    reply = await conversation_engine.handle_message(msg, db)
    return reply


@router.post("/session/create")
async def create_session(
    channel: str = "h5",
    customer_id: int = None,
):
    """创建新会话"""
    session = await session_service.create_session(
        channel=channel,
        customer_id=customer_id,
    )
    return {"session_id": session.session_id, "state": session.state.value}


@router.get("/session/{session_id}")
async def get_session(session_id: str):
    """获取会话状态"""
    session = await session_service.get_session(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="会话不存在")
    return {
        "session_id": session.session_id,
        "state": session.state.value,
        "inquiry_items": [item.model_dump() for item in session.inquiry_items],
        "quote_results": [qr.model_dump() for qr in session.quote_results],
    }
