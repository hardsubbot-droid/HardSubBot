import asyncio
import logging
from pathlib import Path
from telethon import TelegramClient
from telethon.errors import AuthKeyNotFound, AuthKeyUnregistered
from config import API_ID, API_HASH, SESSION_PATH

log = logging.getLogger(__name__)

class AssistantSessionManager:
    """Own exactly one Telethon client for this process/session file."""
    def __init__(self):
        self.client = None
        self._lock = asyncio.Lock()

    async def connect_if_authorized(self) -> bool:
        async with self._lock:
            if self.client and self.client.is_connected():
                return bool(await self.client.is_user_authorized())
            if not API_ID or not API_HASH:
                return False
            client = TelegramClient(SESSION_PATH, API_ID, API_HASH)
            try:
                await client.connect()
                if not await client.is_user_authorized():
                    await client.disconnect()
                    log.info("Assistant session exists but is not authorized")
                    return False
                self.client = client
                me = await client.get_me()
                log.info("Assistant account connected (user id %s)", me.id)
                return True
            except (AuthKeyNotFound, AuthKeyUnregistered):
                log.warning("Assistant authorization key was revoked or not found; session retained")
                try:
                    await client.disconnect()
                finally:
                    self.client = None
                return False
            except Exception:
                log.exception("Assistant connection failed; session retained")
                try:
                    await client.disconnect()
                except Exception:
                    pass
                return False

    async def require_client(self):
        if not self.client or not self.client.is_connected():
            if not await self.connect_if_authorized():
                raise RuntimeError("الحساب المساعد غير متصل أو يحتاج إلى تسجيل الدخول.")
        if not await self.client.is_user_authorized():
            raise RuntimeError("جلسة الحساب المساعد غير مصرح بها؛ أعد ربط الحساب من الخاص.")
        return self.client

    async def begin_login(self):
        from assistant.login import LoginFlow
        async with self._lock:
            if self.client and self.client.is_connected():
                await self.client.disconnect()
            self.client = None
            flow = LoginFlow(SESSION_PATH)
            await flow.connect()
            return flow

    async def adopt_client(self, client):
        if not await client.is_user_authorized():
            raise RuntimeError("الحساب لم يكتمل تسجيل دخوله")
        async with self._lock:
            if self.client and self.client is not client and self.client.is_connected():
                await self.client.disconnect()
            self.client = client

    async def status(self) -> str:
        try:
            client = await self.require_client()
            me = await client.get_me()
            name = " ".join(part for part in (me.first_name, me.last_name) if part) or "بدون اسم"
            return f"✅ الحساب متصل\nالاسم: {name}\nالمعرّف: {me.id}\nالحالة: متصل"
        except Exception:
            return "⚠️ الحساب المساعد غير متصل. استخدم إضافة/إعادة ربط الحساب من الخاص."

    async def disconnect(self):
        async with self._lock:
            if self.client:
                try:
                    await self.client.disconnect()
                finally:
                    self.client = None

    async def remove_session(self):
        await self.disconnect()
        for path in (Path(SESSION_PATH + ".session"), Path(SESSION_PATH + ".session-journal")):
            try:
                path.unlink(missing_ok=True)
            except OSError:
                log.exception("Could not remove assistant session file")

    async def verify_group_access(self, group_id: int):
        client = await self.require_client()
        entity = await client.get_entity(group_id)
        # Accessing the entity validates membership/access; no session data is exposed.
        return entity

AssistantSession = AssistantSessionManager
