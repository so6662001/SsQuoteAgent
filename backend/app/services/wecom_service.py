"""企业微信服务 - 处理回调消息、验证签名"""

import hashlib
import logging
import time
import base64
import struct
import socket
import xml.etree.ElementTree as ET
from typing import Optional

from app.core.config import settings

logger = logging.getLogger(__name__)


class WeComCrypto:
    """企业微信消息加解密"""

    def __init__(self):
        self.token = settings.WECOM_TOKEN
        self.encoding_aes_key = settings.WECOM_ENCODING_AES_KEY
        self.corp_id = settings.WECOM_CORP_ID

    def verify_url(self, msg_signature: str, timestamp: str, nonce: str, echostr: str) -> Optional[str]:
        """验证URL有效性"""
        try:
            signature = self._generate_signature(timestamp, nonce, echostr)
            if signature != msg_signature:
                logger.error("签名验证失败")
                return None
            return self._decrypt(echostr)
        except Exception as e:
            logger.error(f"URL验证失败: {e}")
            return None

    def decrypt_message(self, msg_signature: str, timestamp: str, nonce: str, xml_data: str) -> Optional[dict]:
        """解密消息"""
        try:
            root = ET.fromstring(xml_data)
            encrypt_elem = root.find("Encrypt")
            if encrypt_elem is None:
                return None
            encrypted = encrypt_elem.text

            signature = self._generate_signature(timestamp, nonce, encrypted)
            if signature != msg_signature:
                logger.error("消息签名验证失败")
                return None

            decrypted_xml = self._decrypt(encrypted)
            msg_root = ET.fromstring(decrypted_xml)

            return {
                "to_user": msg_root.findtext("ToUserName", ""),
                "from_user": msg_root.findtext("FromUserName", ""),
                "create_time": msg_root.findtext("CreateTime", ""),
                "msg_type": msg_root.findtext("MsgType", ""),
                "content": msg_root.findtext("Content", ""),
                "msg_id": msg_root.findtext("MsgId", ""),
                "media_id": msg_root.findtext("MediaId", ""),
                "format": msg_root.findtext("Format", ""),
            }
        except Exception as e:
            logger.error(f"消息解密失败: {e}")
            return None

    def _generate_signature(self, timestamp: str, nonce: str, encrypted: str) -> str:
        sort_list = sorted([self.token, timestamp, nonce, encrypted])
        return hashlib.sha1("".join(sort_list).encode("utf-8")).hexdigest()

    def _decrypt(self, encrypted: str) -> str:
        """AES解密 - 简化实现，实际需要完整的PKCS7解密"""
        try:
            from Crypto.Cipher import AES

            aes_key = base64.b64decode(self.encoding_aes_key + "=")
            iv = aes_key[:16]
            cipher = AES.new(aes_key, AES.MODE_CBC, iv)
            decrypted = cipher.decrypt(base64.b64decode(encrypted))

            pad = decrypted[-1]
            content = decrypted[:-pad]
            xml_len = struct.unpack("!I", content[16:20])[0]
            xml_content = content[20:20 + xml_len].decode("utf-8")
            return xml_content
        except ImportError:
            logger.warning("pycryptodome未安装，企业微信加解密不可用")
            return encrypted
        except Exception as e:
            logger.error(f"AES解密失败: {e}")
            return encrypted

    async def download_media(self, media_id: str) -> Optional[bytes]:
        """下载企业微信媒体文件（语音等）"""
        import httpx

        try:
            access_token = await self._get_access_token()
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.get(
                    "https://qyapi.weixin.qq.com/cgi-bin/media/get",
                    params={"access_token": access_token, "media_id": media_id},
                )
                if resp.status_code == 200 and "application/json" not in resp.headers.get("content-type", ""):
                    return resp.content
                logger.error(f"下载媒体失败: {resp.text}")
                return None
        except Exception as e:
            logger.error(f"下载媒体异常: {e}")
            return None

    async def _get_access_token(self) -> str:
        import httpx
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                "https://qyapi.weixin.qq.com/cgi-bin/gettoken",
                params={
                    "corpid": settings.WECOM_CORP_ID,
                    "corpsecret": settings.WECOM_SECRET,
                },
            )
            return resp.json().get("access_token", "")


wecom_crypto = WeComCrypto()
