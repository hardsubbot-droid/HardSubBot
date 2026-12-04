import logging
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, ContextTypes, filters
from telethon.errors import PhoneCodeExpiredError, PhoneCodeInvalidError, PhoneNumberInvalidError, FloodWaitError, PasswordHashInvalidError
from config import OWNER_ID, GROUP_ID, MAX_VIDEO_SIZE
from bot.keyboards import main_menu, assistant_keyboard, task_keyboard, cancel_login_keyboard, confirm_remove_keyboard

log = logging.getLogger(__name__)
login_flows = {}
pending_media = {}

def is_owner(update):
    return bool(update.effective_user and update.effective_user.id == OWNER_ID)

def authorized_group(chat_id):
    return chat_id == GROUP_ID

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update):
        await update.effective_message.reply_text("هذا البوت خاص بالمالك فقط.")
        return
    await update.effective_message.reply_text("مرحبًا بك في HardSubBot. أرسل الفيديو ثم ملف SRT أو ASS إلى مجموعة العمل.", reply_markup=main_menu())

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if is_owner(update):
        await update.effective_message.reply_text("في المجموعة الخاصة: أرسل فيديو ثم ملف .srt أو .ass من حساب المالك. ستبدأ المهمة تلقائيًا بعد استلام الملف.")

async def callbacks(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    if user_id != OWNER_ID:
        await query.message.reply_text("غير مصرح.")
        return
    data = query.data or ""
    assistant = context.application.bot_data["assistant"]
    if data in ("home", "start_processing"):
        await query.message.reply_text("أرسل الفيديو ثم ملف SRT أو ASS إلى مجموعة العمل." if data == "start_processing" else "القائمة الرئيسية", reply_markup=main_menu())
    elif data in ("assistant_menu",):
        await query.message.reply_text("إدارة الحساب المساعد:", reply_markup=assistant_keyboard())
    elif data == "assistant_login":
        old = login_flows.pop(user_id, None)
        if old:
            await old.cancel()
        try:
            login_flows[user_id] = await assistant.begin_login()
            context.user_data["login_state"] = "phone"
            await query.message.reply_text("أرسل رقم الهاتف مع مفتاح الدولة، مثل +967XXXXXXXXX. أرسل الرمز وكلمة المرور في هذه المحادثة الخاصة فقط.", reply_markup=cancel_login_keyboard())
        except Exception:
            log.exception("Could not start assistant login")
            await query.message.reply_text("تعذر بدء الربط. تحقق من API_ID وAPI_HASH ثم أعد المحاولة.")
    elif data == "assistant_status":
        await query.message.reply_text(await assistant.status(), reply_markup=assistant_keyboard())
    elif data == "assistant_disconnect":
        await assistant.disconnect()
        await query.message.reply_text("تم فصل الحساب مع الاحتفاظ بملف الجلسة. أعد الربط عند الحاجة.", reply_markup=assistant_keyboard())
    elif data == "assistant_remove_confirm":
        await query.message.reply_text("سيؤدي ذلك إلى حذف جلسة Telethon المحفوظة من التخزين. هل تريد المتابعة؟", reply_markup=confirm_remove_keyboard())
    elif data == "assistant_remove":
        await assistant.remove_session()
        await query.message.reply_text("تم حذف الجلسة المحفوظة. يلزم تسجيل الدخول مجددًا.", reply_markup=assistant_keyboard())
    elif data == "login_cancel":
        flow = login_flows.pop(user_id, None)
        context.user_data.pop("login_state", None)
        if flow:
            await flow.cancel()
        await query.message.reply_text("تم إلغاء تسجيل الدخول.")
    elif data == "bot_status":
        manager = context.application.bot_data["task_manager"]
        await query.message.reply_text(f"✅ البوت يعمل بنمط Polling\nالحساب المساعد: {await assistant.status()}\nالمهام: {len(manager.jobs)}", reply_markup=main_menu())
    elif data == "settings":
        await query.message.reply_text(f"مجموعة العمل المضبوطة: {GROUP_ID}\nالمعالجة: FFmpeg / H.264\nالخط: إعدادات البيئة", reply_markup=main_menu())
    elif data == "tasks":
        manager = context.application.bot_data["task_manager"]
        await query.message.reply_text(await manager.list_for_user(user_id))
    elif data.startswith("cancel:"):
        result = await context.application.bot_data["task_manager"].cancel(data.split(":", 1)[1], user_id, is_owner=True)
        await query.message.reply_text(result)

def _media_kind(message):
    if message.video or (message.document and (message.document.mime_type or "").startswith("video/")):
        return "video"
    if message.document and (message.document.file_name or "").lower().endswith((".srt", ".ass")):
        return "subtitle"
    return None

async def on_media(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message
    if not message or not authorized_group(message.chat_id) or not is_owner(update):
        return
    kind = _media_kind(message)
    if not kind:
        return
    key = (message.chat_id, update.effective_user.id)
    if kind == "video":
        media = message.video or message.document
        if media.file_size and media.file_size > MAX_VIDEO_SIZE:
            await message.reply_text("حجم الفيديو يتجاوز الحد المسموح.")
            return
        pending_media[key] = {"video_message_id": message.message_id, "video_name": getattr(media, "file_name", None) or "video"}
        await message.reply_text("تم استلام الفيديو. أرسل ملف SRT أو ASS الآن.")
        return
    pending = pending_media.pop(key, None)
    if not pending:
        await message.reply_text("أرسل الفيديو أولًا في هذه المجموعة، ثم ملف SRT أو ASS.")
        return
    manager = context.application.bot_data["task_manager"]
    task = await manager.create_task(chat_id=message.chat_id, user_id=update.effective_user.id,
        video_message_id=pending["video_message_id"], subtitle_message_id=message.message_id,
        video_name=pending["video_name"], subtitle_name=message.document.file_name or "subtitle.srt")
    position = await manager.enqueue(task.task_id, update.effective_user.id)
    await message.reply_text(f"تمت إضافة المهمة {task.task_id} إلى قائمة الانتظار.\nالموضع: {position}", reply_markup=task_keyboard(task.task_id))

async def private_login_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if not user or user.id != OWNER_ID or update.effective_chat.type != "private":
        return
    flow = login_flows.get(user.id)
    if not flow:
        return
    msg = update.effective_message
    text = (msg.text or "").strip()
    try:
        state = context.user_data.get("login_state", "phone")
        if state == "phone":
            await flow.begin(text)
            context.user_data["login_state"] = "code"
            await msg.reply_text("أرسل رمز تسجيل الدخول الذي وصلك من Telegram هنا.")
        elif state == "code":
            result = await flow.submit_code(text)
            if result == "password":
                context.user_data["login_state"] = "password"
                await msg.reply_text("الحساب محمي بالتحقق بخطوتين. أرسل كلمة المرور هنا.")
            else:
                await _complete_login(msg, user.id, context, flow)
        elif state == "password":
            await flow.submit_password(text)
            await _complete_login(msg, user.id, context, flow)
    except PhoneCodeInvalidError:
        await msg.reply_text("رمز التحقق غير صحيح. أعد إرسال الرمز.")
    except PhoneCodeExpiredError:
        await msg.reply_text("انتهت صلاحية الرمز. ابدأ الربط مجددًا من زر الحساب المساعد.")
        await flow.cancel(); login_flows.pop(user.id, None); context.user_data.pop("login_state", None)
    except PhoneNumberInvalidError:
        context.user_data["login_state"] = "phone"
        await msg.reply_text("رقم الهاتف غير صالح. أرسله بصيغة دولية مثل +967XXXXXXXXX.")
    except PasswordHashInvalidError:
        await msg.reply_text("كلمة مرور التحقق بخطوتين غير صحيحة. حاول مجددًا.")
    except FloodWaitError as exc:
        await msg.reply_text(f"فرض Telegram انتظارًا أمنيًا لمدة {exc.seconds} ثانية. حاول لاحقًا.")
    except Exception as exc:
        # Never log submitted text, verification codes, or passwords.
        log.warning("Assistant login step failed (%s)", type(exc).__name__)
        await msg.reply_text("تعذر إكمال تسجيل الدخول. تحقق من البيانات أو أعد المحاولة.")
    finally:
        try:
            await msg.delete()
        except Exception:
            pass

async def _complete_login(message, user_id, context, flow):
    me = await flow.finish()
    await context.application.bot_data["assistant"].adopt_client(flow.client)
    login_flows.pop(user_id, None)
    context.user_data.pop("login_state", None)
    name = " ".join(part for part in (me.first_name, me.last_name) if part) or "بدون اسم"
    await message.reply_text(f"✅ تم ربط الحساب المساعد بنجاح\nالاسم: {name}\nالمعرّف: {me.id}\nالحالة: متصل", reply_markup=assistant_keyboard())

async def group_membership_check(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat and update.effective_chat.id == GROUP_ID and is_owner(update):
        try:
            await context.application.bot_data["assistant"].verify_group_access(GROUP_ID)
        except Exception:
            log.warning("Assistant cannot currently access the configured group")

def register_handlers(application: Application):
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CallbackQueryHandler(callbacks))
    application.add_handler(MessageHandler(filters.ChatType.PRIVATE & filters.TEXT & ~filters.COMMAND, private_login_text))
    application.add_handler(MessageHandler(filters.Chat(GROUP_ID) & (filters.VIDEO | filters.Document.ALL), on_media))
