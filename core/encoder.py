import asyncio
import json
from pathlib import Path
from config import VIDEO_PRESET, VIDEO_CRF, VIDEO_CODEC, SUBTITLE_FONT, SUBTITLE_SIZE, SUBTITLE_MARGIN

def escape_subtitle_path(path: Path) -> str:
    # Escape characters parsed by FFmpeg's filter-option and filtergraph parsers.
    value = str(path.resolve()).replace("\\", r"\\").replace(":", r"\:")
    for char in ("'", ",", "[", "]"):
        value = value.replace(char, "\\" + char)
    return value

async def probe_metadata(video: Path) -> dict:
    proc = await asyncio.create_subprocess_exec("ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type,width,height,avg_frame_rate", "-of", "json", str(video), stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
    stdout, stderr = await proc.communicate()
    if proc.returncode != 0:
        raise RuntimeError(stderr.decode(errors="replace")[-1500:])
    data = json.loads(stdout.decode())
    duration = float(data.get("format", {}).get("duration", 0))
    if duration <= 0:
        raise RuntimeError("FFprobe could not determine a valid video duration")
    return {"duration": duration, "streams": data.get("streams", [])}

async def probe_duration(video: Path) -> float:
    return (await probe_metadata(video))["duration"]

async def hardcode(video: Path, subtitle: Path, output: Path, on_progress, cancel_event):
    metadata = await probe_metadata(video)
    duration = metadata["duration"]
    is_ass = subtitle.suffix.lower() == ".ass"
    options = f"subtitles='{escape_subtitle_path(subtitle)}'"
    if not is_ass:
        style = f"FontName={SUBTITLE_FONT},FontSize={SUBTITLE_SIZE},Outline=2,Shadow=1,MarginV={SUBTITLE_MARGIN},Alignment=2"
        options += f":force_style='{style}'"
    output.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-y", "-hide_banner", "-i", str(video), "-vf", options,
           "-c:v", VIDEO_CODEC, "-preset", VIDEO_PRESET, "-crf", str(VIDEO_CRF),
           "-c:a", "copy", "-movflags", "+faststart", "-progress", "pipe:1", "-nostats", str(output)]
    proc = await asyncio.create_subprocess_exec(*cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
    async def read_stderr():
        lines = []
        while True:
            line = await proc.stderr.readline()
            if not line:
                break
            lines.append(line.decode(errors="replace"))
            if len(lines) > 120:
                lines.pop(0)
        return "".join(lines)
    stderr_task = asyncio.create_task(read_stderr())
    try:
        while True:
            if cancel_event.is_set():
                proc.terminate()
                try:
                    await asyncio.wait_for(proc.wait(), timeout=8)
                except asyncio.TimeoutError:
                    proc.kill(); await proc.wait()
                raise asyncio.CancelledError()
            try:
                line = await asyncio.wait_for(proc.stdout.readline(), timeout=0.5)
            except asyncio.TimeoutError:
                continue
            if not line:
                break
            decoded = line.decode(errors="replace").strip()
            if decoded.startswith("out_time_ms="):
                try:
                    elapsed = int(decoded.split("=", 1)[1]) / 1_000_000
                    await on_progress(min(99.0, max(0.0, elapsed / duration * 100)))
                except (ValueError, ZeroDivisionError):
                    pass
        code = await proc.wait()
        stderr = await stderr_task
        if code != 0:
            raise RuntimeError(stderr[-2500:] or f"FFmpeg exited with code {code}")
        if not output.is_file() or output.stat().st_size == 0:
            raise RuntimeError("FFmpeg produced no output")
        await on_progress(100.0)
        return output
    finally:
        if proc.returncode is None:
            proc.kill(); await proc.wait()
        if not stderr_task.done():
            stderr_task.cancel()
            await asyncio.gather(stderr_task, return_exceptions=True)
