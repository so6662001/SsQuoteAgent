"""
聊天/询价 API 路由
统一的消息入口，支持 H5 和企业微信
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.schemas.schemas import MessageInput, BotResponse
from app.services.conversation_manager import conversation_manager

router = APIRouter(prefix="/api/chat", tags=["聊天"])


@router.post("/message", response_model=BotResponse)
async def send_message(
    msg: MessageInput,
    db: AsyncSession = Depends(get_db),
):
    """
    发送消息给报价机器人
    支持文字和语音输入，自动识别询价信息并进行多轮对话
    """
    try:
        response = await conversation_manager.handle_message(db, msg)
        return response
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"处理消息失败: {str(e)}")


@router.get("/session/{session_id}")
async def get_session(
    session_id: str,
    db: AsyncSession = Depends(get_db),
):
    """获取会话详情"""
    from sqlalchemy import select
    from app.models.models import QuoteSession

    result = await db.execute(
        select(QuoteSession).where(QuoteSession.session_id == session_id)
    )
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="会话不存在")

    return {
        "session_id": session.session_id,
        "status": session.status.value if session.status else "unknown",
        "inquiry_items": session.inquiry_items,
        "quote_result": session.quote_result,
        "messages": session.messages,
        "created_at": session.created_at.isoformat() if session.created_at else None,
    }
