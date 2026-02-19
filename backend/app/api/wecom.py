"""
企业微信回调接口
处理企业微信消息推送，包括文字消息和语音消息
"""
import hashlib
import time
import xml.etree.ElementTree as ET
from fastapi import APIRouter, Request, Query, Depends, Response
from sqlalchemy.ext.asyncio import AsyncSession
from loguru import logger

from app.core.config import settings
from app.core.database import get_db
from app.schemas.schemas import MessageInput
from app.services.conversation_manager import conversation_manager

router = APIRouter(prefix="/api/wecom", tags=["企业微信"])


@router.get("/callback")
async def verify_callback(
    msg_signature: str = Query(...),
    timestamp: str = Query(...),
    nonce: str = Query(...),
    echostr: str = Query(...),
):
    """企业微信回调URL验证"""
    token = settings.WECOM_TOKEN

    sort_list = sorted([token, timestamp, nonce, echostr])
    sort_str = "".join(sort_list)
    sha1 = hashlib.sha1(sort_str.encode()).hexdigest()

    if sha1 == msg_signature:
        return Response(content=echostr, media_type="text/plain")

    return Response(content="验证失败", status_code=403)


@router.post("/callback")
async def handle_callback(
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """处理企业微信消息推送"""
    try:
        body = await request.body()
        xml_data = body.decode("utf-8")

        root = ET.fromstring(xml_data)
        msg_type = root.findtext("MsgType", "")
        from_user = root.findtext("FromUserName", "")
        content = root.findtext("Content", "")
        media_id = root.findtext("MediaId", "")

        logger.info(f"收到企业微信消息: type={msg_type}, from={from_user}")

        if msg_type == "text":
            msg = MessageInput(
                channel="wecom",
                message_type="text",
                content=content,
                wecom_userid=from_user,
            )
        elif msg_type == "voice":
            recognition = root.findtext("Recognition", "")
            if recognition:
                msg = MessageInput(
                    channel="wecom",
                    message_type="text",
                    content=recognition,
                    wecom_userid=from_user,
                )
            else:
                msg = MessageInput(
                    channel="wecom",
                    message_type="voice",
                    voice_data=media_id,
                    wecom_userid=from_user,
                )
        else:
            return _build_xml_response(from_user, "暂不支持该消息类型，请发送文字或语音消息。")

        response = await conversation_manager.handle_message(db, msg)

        return _build_xml_response(from_user, response.message)

    except Exception as e:
        logger.error(f"处理企业微信消息失败: {e}")
        return _build_xml_response("", "系统繁忙，请稍后重试。")


def _build_xml_response(to_user: str, content: str) -> Response:
    """构建企业微信XML响应"""
    xml = f"""<xml>
<ToUserName><![CDATA[{to_user}]]></ToUserName>
<FromUserName><![CDATA[{settings.WECOM_CORP_ID}]]></FromUserName>
<CreateTime>{int(time.time())}</CreateTime>
<MsgType><![CDATA[text]]></MsgType>
<Content><![CDATA[{content}]]></Content>
</xml>"""
    return Response(content=xml, media_type="application/xml")
