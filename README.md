# HardSubBot

Telegram bot for burning Arabic SRT/ASS subtitles into videos using FFmpeg. The main bot uses python-telegram-bot polling; a separately authenticated Telethon assistant downloads source media and uploads results. Google Colab is supported without Flask, Replit, Docker, or a VPS.

## Features

- Owner-only private bot controls and a configured private work group.
- Telethon assistant account linked and managed in the bot's private chat.
- SRT and styled ASS subtitle support, Arabic-capable libass rendering, H.264 output, real FFmpeg progress, queue and cancellation.
- Google Drive-persistent Telethon session storage in Colab; temporary media kept under `/content/HardSubBot/tmp`.

## Architecture

`main.py` starts polling. `bot/handlers.py` handles owner and group messages; `assistant/session_manager.py` owns one Telethon session/client; `core/task_manager.py` queues jobs; `core/downloader.py`, `core/subtitle.py`, and `core/encoder.py` perform media work. Only the assistant account transports large media. The Bot API is not used for source/output transfers.

## Google Colab setup (recommended)

1. Open `HardSubBot_Colab.ipynb` in Colab and run cells from top to bottom.
2. Mount Google Drive when prompted. The notebook checks out this repository to `/content/HardSubBot`, installs FFmpeg, libass and requirements, then creates persistent `MyDrive/HardSubBotData/sessions` and temporary `/content/HardSubBot/tmp`.
3. Add Colab Secrets named exactly `BOT_TOKEN`, `API_ID`, `API_HASH`, `OWNER_ID`, and `GROUP_ID` (enable notebook access). Values are read without displaying them. `GROUP_ID` is the numeric ID of the private supergroup, usually a negative number.
4. Run configuration validation and session check cells. A first run legitimately has no assistant session.
5. Run the final polling cell. In the bot's private chat send `/start`, choose **الحساب المساعد**, then add/reconnect. Submit phone, Telegram code and (if needed) 2FA password in private chat only. The bot attempts to delete these submitted messages after handling them; do not share the chat or credentials.

The Drive session file is sensitive and provides access to the assistant account. Keep Drive private and never commit or share its `.session` file. Colab runtimes are temporary and can disconnect or be reclaimed; active jobs and queue state are in memory and will not resume. Drive preserves the assistant login, not runtime uptime or temporary media.

## GitHub/local setup

Use Python 3.11+, install FFmpeg/FFprobe with the libass filter and an Arabic font, then:

```bash
cp .env.example .env
# Fill the five required values in .env securely
python -m pip install -r requirements.txt
python main.py
```

Never commit `.env` or session files. Keep the bot and assistant in the configured private group. Disable BotFather privacy mode or grant the bot access to group media messages; give the assistant access to read/download messages and send videos. The bot currently accepts processing media only from the configured owner.

## Group workflow

Send one video from the owner account to the configured group, then send its `.srt` or `.ass` file from that same account. Each subtitle pairs with that owner's most recently pending video. The task is automatically queued and progress is edited in one message. Use its cancel button to stop the job. Avoid overlapping video/subtitle pairs: for deterministic pairing send each video followed by its subtitle before sending another video.

## Assistant account controls

In the private chat use the assistant menu to add/reconnect, inspect status, disconnect while retaining the Drive session, or explicitly remove the saved session. Only `OWNER_ID` may invoke these controls. A Telegram login code and 2FA password are transiently processed in memory and are not intentionally logged or persisted. Telegram may impose a flood wait. A revoked/invalid session is reported but is not automatically deleted.

## Configuration

Required: `BOT_TOKEN`, `API_ID`, `API_HASH`, `OWNER_ID`, `GROUP_ID`. Optional: `MAX_VIDEO_SIZE`, `MAX_CONCURRENT_JOBS` (default 1), `VIDEO_CODEC`, `VIDEO_PRESET`, `VIDEO_CRF`, `SUBTITLE_FONT`, `SUBTITLE_SIZE`, `SUBTITLE_MARGIN`, `SESSION_DIR`, `TEMP_DIR`. Do not expose secrets in notebook outputs or source control. ASS styling is preserved; SRT style uses configured font, size and bottom margin.

## Limitations and troubleshooting

- Colab is not guaranteed 24/7 hosting. Disconnecting/restarting stops polling, active work and in-memory jobs.
- Google Drive mounted filesystems can be slower or less reliable for active SQLite session I/O than local disk. The configured session lives on Drive for persistence; do not run two processes against it concurrently.
- Telegram account, group membership, file-size limits and account-specific download/upload limits apply. The configured maximum is not a Telegram guarantee.
- `ffmpeg -filters | grep subtitles` should show the subtitles filter; install `ffmpeg`, `libass`, fontconfig and `fonts-noto-core` if absent. Verify `ffmpeg -version` and `ffprobe -version`.
- If the assistant cannot access messages, verify it joined the exact configured group and can read/send media. Check the Bot API bot has group message access too.
- If login codes expire or are rejected, restart assistant linking. For flood waits, wait the stated duration. A lost/revoked session can be explicitly removed and re-linked.
- For upload or download failures, check available disk space and Telegram limits. Temporary files are cleaned after each job; interrupted runtime files may require manual cleanup.

## English / العربية

واجهة المستخدم ورسائل التشغيل عربية. هذا المشروع يعالج الفيديو محليًا في بيئة Colab ولا يضمن تشغيلًا دائمًا. احفظ الجلسة في Google Drive، واجعل المجلد خاصًا. أضف البوت والحساب المساعد إلى مجموعة خاصة واحدة، واضبط `GROUP_ID` و`OWNER_ID` بدقة. أرسل الفيديو ثم ملف الترجمة من حساب المالك. يدعم SRT وASS مع الحفاظ على تنسيق ASS قدر الإمكان. لا ترسل رمز Telegram أو كلمة مرور التحقق بخطوتين في مجموعة، ولا ترفع ملفات الجلسة أو الأسرار إلى GitHub.

## Validation

The notebook checks configuration, imports, session authorization, FFmpeg and FFprobe before launch. Live authentication, group access, Telegram transfers and end-to-end Arabic rendering still require real account credentials and a test media pair; do not treat static checks as a live Telegram test.
