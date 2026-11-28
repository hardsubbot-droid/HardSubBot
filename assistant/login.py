from telethon import TelegramClient
from telethon.errors import SessionPasswordNeededError
from telethon.errors import PhoneCodeExpiredError, PhoneCodeInvalidError, PhoneNumberInvalidError
from telethon.errors import FloodWaitError
from config import API_ID, API_HASH

class LoginFlow:
    def __init__(self, session_path: str):
        if not API_ID or not API_HASH:
            raise RuntimeError("API_ID/API_HASH are not configured")
        self.client = TelegramClient(session_path, API_ID, API_HASH)
        self.state = "phone"
        self.phone = None
        self.phone_code_hash = None

    async def connect(self):
        await self.client.connect()

    async def begin(self, phone):
        phone = phone.strip()
        if not phone.startswith("+") or not phone[1:].isdigit():
            raise ValueError("أدخل رقم الهاتف بصيغة دولية مع + ومفتاح الدولة.")
        self.phone = phone
        sent = await self.client.send_code_request(phone)
        self.phone_code_hash = sent.phone_code_hash
        self.state = "code"

    async def submit_code(self, code):
        try:
            await self.client.sign_in(phone=self.phone, code=code.strip(), phone_code_hash=self.phone_code_hash)
            self.state = "done"
            return "done"
        except SessionPasswordNeededError:
            self.state = "password"
            return "password"

    async def submit_password(self, password):
        await self.client.sign_in(password=password)
        self.state = "done"

    async def finish(self):
        if not await self.client.is_user_authorized():
            raise RuntimeError("تعذر التحقق من صلاحية جلسة الحساب")
        return await self.client.get_me()

    async def cancel(self):
        try:
            if self.client.is_connected():
                await self.client.disconnect()
        except Exception:
            pass

# Re-exported for callers/tests that need precise user-facing classification.
LOGIN_ERRORS = (PhoneCodeExpiredError, PhoneCodeInvalidError, PhoneNumberInvalidError, FloodWaitError)
