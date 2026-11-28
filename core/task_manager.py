import asyncio
import logging
import secrets
from dataclasses import dataclass, field
from pathlib import Path
from config import DOWNLOAD_DIR, OUTPUT_DIR, TEMP_DIR, MAX_CONCURRENT_JOBS
from core.downloader import download_group_message
from core.subtitle import normalize_subtitle
from core.encoder import hardcode
from core.progress import progress_bar
from bot.keyboards import task_keyboard

log = logging.getLogger(__name__)

@dataclass
class Job:
    task_id: str
    chat_id: int
    user_id: int
    video_message_id: int
    subtitle_message_id: int
    video_name: str
    subtitle_name: str = "subtitle.srt"
    status: str = "Waiting"
    percent: float = 0.0
    cancel_event: asyncio.Event = field(default_factory=asyncio.Event)
    progress_message_id: int = 0
    worker_task: asyncio.Task | None = None

class TaskManager:
    def __init__(self, application):
        self.application = application
        self.jobs = {}
        self.queue = asyncio.Queue()
        self.workers = []
        self.active = set()

    async def start(self):
        self.workers = [asyncio.create_task(self.worker(), name=f"job-worker-{i}") for i in range(MAX_CONCURRENT_JOBS)]

    async def stop(self):
        for worker in self.workers:
            worker.cancel()
        await asyncio.gather(*self.workers, return_exceptions=True)

    async def create_task(self, **kwargs):
        task_id = secrets.token_hex(4)
        job = Job(task_id=task_id, **kwargs)
        self.jobs[task_id] = job
        return job

    async def enqueue(self, task_id, user_id):
        job = self.jobs.get(task_id)
        if not job:
            return "المهمة غير موجودة."
        if job.user_id != user_id:
            return "غير مصرح لك ببدء هذه المهمة."
        if job.status != "Waiting":
            return "هذه المهمة بدأت بالفعل أو انتهت."
        job.status = "Queued"
        await self.queue.put(task_id)
        return self.queue.qsize()

    async def cancel(self, task_id, user_id, is_owner=False):
        job = self.jobs.get(task_id)
        if not job:
            return "المهمة غير موجودة."
        if job.user_id != user_id and not is_owner:
            return "غير مصرح لك بإلغاء هذه المهمة."
        if job.status in ("Completed", "Failed", "Cancelled"):
            return "المهمة منتهية بالفعل."
        job.cancel_event.set()
        if job.status in ("Waiting", "Queued"):
            job.status = "Cancelled"
        return "تم إرسال طلب إلغاء المهمة."

    async def list_for_user(self, user_id):
        rows = [f"{j.task_id}: {j.status} ({j.percent:.1f}%)" for j in self.jobs.values() if j.user_id == user_id]
        return "\n".join(rows[-15:]) or "لا توجد مهام."

    async def notify(self, job, text, markup=None):
        try:
            if job.progress_message_id:
                await self.application.bot.edit_message_text(chat_id=job.chat_id, message_id=job.progress_message_id, text=text, reply_markup=markup)
            else:
                msg = await self.application.bot.send_message(chat_id=job.chat_id, text=text, reply_markup=markup)
                job.progress_message_id = msg.message_id
        except Exception:
            log.warning("Could not update task message %s", job.task_id, exc_info=True)

    async def worker(self):
        while True:
            task_id = await self.queue.get()
            job = self.jobs.get(task_id)
            try:
                if not job or job.status == "Cancelled":
                    continue
                self.active.add(task_id)
                job.worker_task = asyncio.current_task()
                await self.process(job)
            except asyncio.CancelledError:
                if job:
                    job.status = "Cancelled"
                    await self.notify(job, f"⛔ ألغيت المهمة {task_id}")
                if asyncio.current_task().cancelling():
                    raise
            except Exception as exc:
                if job:
                    job.status = "Failed"
                    log.exception("Task %s failed", task_id)
                    await self.notify(job, f"❌ فشلت المهمة {task_id}: {type(exc).__name__}: {str(exc)[:350]}")
            finally:
                self.active.discard(task_id)
                self.queue.task_done()

    async def process(self, job):
        assistant = self.application.bot_data["assistant"]
        client = await assistant.require_client()
        try:
            await assistant.verify_group_access(job.chat_id)
        except Exception as exc:
            raise RuntimeError("الحساب المساعد غير موجود في مجموعة العمل أو لا يستطيع الوصول إليها") from exc
        video = Path(DOWNLOAD_DIR) / f"{job.task_id}_video"
        raw_subtitle = Path(DOWNLOAD_DIR) / f"{job.task_id}_{Path(job.subtitle_name).suffix.lower().lstrip('.') or 'srt'}"
        subtitle = Path(TEMP_DIR) / f"{job.task_id}{raw_subtitle.suffix}"
        output = Path(OUTPUT_DIR) / f"{job.task_id}_hardsub.mp4"
        paths = (video, raw_subtitle, subtitle, output)
        try:
            job.status = "Downloading video"
            await self.notify(job, f"⬇️ تنزيل الفيديو للمهمة {job.task_id}", task_keyboard(job.task_id))
            await download_group_message(client, job.chat_id, job.video_message_id, video, job.cancel_event)
            job.status = "Downloading subtitle"
            await download_group_message(client, job.chat_id, job.subtitle_message_id, raw_subtitle, job.cancel_event)
            job.status = "Validating subtitles"
            normalize_subtitle(raw_subtitle, subtitle)

            async def update_progress(percent):
                job.percent = percent
                job.status = "Burning subtitles"
                # Limit edits to roughly one per percentage point.
                if int(percent) != getattr(job, "_last_notified", -1):
                    job._last_notified = int(percent)
                    await self.notify(job, f"🎬 معالجة الفيديو\nالمهمة: {job.task_id}\nالتقدم: {percent:.1f}%\n{progress_bar(percent)}\nالحالة: حرق الترجمة", task_keyboard(job.task_id))

            await hardcode(video, subtitle, output, update_progress, job.cancel_event)
            if job.cancel_event.is_set():
                raise asyncio.CancelledError()
            job.status = "Uploading"
            await self.notify(job, f"⬆️ رفع الناتج للمهمة {job.task_id}...", task_keyboard(job.task_id))
            last_upload = -1
            def upload_progress(current, total):
                nonlocal last_upload
                if job.cancel_event.is_set():
                    raise asyncio.CancelledError()
                pct = int(current * 100 / total) if total else 0
                if pct != last_upload:
                    last_upload = pct
                    asyncio.get_running_loop().create_task(self.notify(job, f"⬆️ رفع الفيديو: {pct}%", task_keyboard(job.task_id)))
            await client.send_file(job.chat_id, str(output), caption=f"✅ اكتملت الترجمة الصلبة\nالمهمة: {job.task_id}", force_document=False, progress_callback=upload_progress)
            job.status = "Completed"
            await self.notify(job, f"✅ اكتملت المهمة {job.task_id}")
        except asyncio.CancelledError:
            job.status = "Cancelled"
            await self.notify(job, f"⛔ ألغيت المهمة {job.task_id}")
            raise
        finally:
            for path in paths:
                try:
                    path.unlink(missing_ok=True)
                except OSError:
                    log.warning("Could not remove temporary file %s", path)
