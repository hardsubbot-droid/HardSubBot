from telegram import InlineKeyboardButton, InlineKeyboardMarkup

def main_menu():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🎬 بدء المعالجة", callback_data="start_processing")],
        [InlineKeyboardButton("👤 الحساب المساعد", callback_data="assistant_menu")],
        [InlineKeyboardButton("📊 حالة البوت", callback_data="bot_status")],
        [InlineKeyboardButton("⚙️ الإعدادات", callback_data="settings")],
        [InlineKeyboardButton("❌ إلغاء مهمة", callback_data="tasks")],
    ])

def assistant_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("➕ إضافة الحساب", callback_data="assistant_login"), InlineKeyboardButton("🔄 إعادة الربط", callback_data="assistant_login")],
        [InlineKeyboardButton("📊 حالة الحساب", callback_data="assistant_status")],
        [InlineKeyboardButton("⏏️ فصل الحساب", callback_data="assistant_disconnect")],
        [InlineKeyboardButton("🗑 حذف الجلسة المحفوظة", callback_data="assistant_remove_confirm")],
        [InlineKeyboardButton("⬅️ القائمة", callback_data="home")],
    ])

def confirm_remove_keyboard():
    return InlineKeyboardMarkup([[InlineKeyboardButton("تأكيد حذف الجلسة", callback_data="assistant_remove"), InlineKeyboardButton("إلغاء", callback_data="assistant_menu")]])

def task_keyboard(task_id):
    return InlineKeyboardMarkup([[InlineKeyboardButton("❌ إلغاء المهمة", callback_data=f"cancel:{task_id}")]])

def cancel_login_keyboard():
    return InlineKeyboardMarkup([[InlineKeyboardButton("إلغاء تسجيل الدخول", callback_data="login_cancel")]])
