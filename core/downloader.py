from pathlib import Path
from config import MAX_VIDEO_SIZE

async def download_group_message(client, chat_id: int, message_id: int, destination: Path, cancel_event=None):
    if not await client.is_user_authorized():
        raise RuntimeError("Assistant account session is not authorized")
    message = await client.get_messages(chat_id, ids=message_id)
    if not message or not message.media:
        raise ValueError(f"Media message {message_id} was not found")
    size = getattr(message.file, "size", None)
    if size and size > MAX_VIDEO_SIZE:
        raise ValueError("File exceeds configured maximum size")
    destination.parent.mkdir(parents=True, exist_ok=True)
    def progress(current, total):
        if cancel_event and cancel_event.is_set():
            raise InterruptedError("Download cancelled")
    result = await client.download_media(message, file=str(destination), progress_callback=progress)
    if cancel_event and cancel_event.is_set():
        raise InterruptedError("Download cancelled")
    if not result or not destination.is_file() or destination.stat().st_size == 0:
        raise RuntimeError("Telegram media download failed or produced an empty file")
    if size and destination.stat().st_size != size:
        raise RuntimeError("Downloaded file size does not match Telegram metadata")
    return destination
