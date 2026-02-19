"""会话管理服务 - 基于内存/Redis的会话状态管理"""

import json
import uuid
import logging
from typing import Optional
from app.schemas.quote import SessionData, SessionState
from app.core.config import settings

logger = logging.getLogger(__name__)

_sessions: dict[str, str] = {}


class SessionService:
    """会话管理，支持内存模式和Redis模式"""

    def __init__(self):
        self._redis = None
        self._use_redis = False

    async def init_redis(self):
        try:
            import redis.asyncio as aioredis
            self._redis = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
            await self._redis.ping()
            self._use_redis = True
            logger.info("Redis会话存储初始化成功")
        except Exception as e:
            logger.warning(f"Redis不可用，使用内存存储: {e}")
            self._use_redis = False

    def generate_session_id(self) -> str:
        return str(uuid.uuid4())

    async def get_session(self, session_id: str) -> Optional[SessionData]:
        raw = None
        if self._use_redis:
            raw = await self._redis.get(f"session:{session_id}")
        else:
            raw = _sessions.get(session_id)

        if raw is None:
            return None
        return SessionData.model_validate_json(raw)

    async def save_session(self, session: SessionData):
        raw = session.model_dump_json()
        if self._use_redis:
            await self._redis.setex(
                f"session:{session.session_id}",
                settings.SESSION_TTL_SECONDS,
                raw,
            )
        else:
            _sessions[session.session_id] = raw

    async def create_session(
        self,
        channel: str = "h5",
        customer_id: Optional[int] = None,
    ) -> SessionData:
        session = SessionData(
            session_id=self.generate_session_id(),
            customer_id=customer_id,
            channel=channel,
            state=SessionState.IDLE,
        )
        await self.save_session(session)
        return session

    async def delete_session(self, session_id: str):
        if self._use_redis:
            await self._redis.delete(f"session:{session_id}")
        else:
            _sessions.pop(session_id, None)


session_service = SessionService()
