from pathlib import Path
import re

TIMESTAMP = re.compile(r"^\s*\d{2}:\d{2}:\d{2}[,.]\d{3}\s+-->\s+\d{2}:\d{2}:\d{2}[,.]\d{3}")

def normalize_srt(source: Path, destination: Path):
    raw = source.read_bytes()
    text = None
    for encoding in ("utf-8-sig", "utf-8", "cp1256", "windows-1252"):
        try:
            text = raw.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        raise ValueError("تعذر تحديد ترميز ملف الترجمة")
    text = text.replace("\r\n", "\n").replace("\r", "\n").strip()
    blocks = [b.strip() for b in re.split(r"\n\s*\n", text) if b.strip()]
    valid = sum(any(TIMESTAMP.match(line) for line in block.splitlines()) for block in blocks)
    if valid == 0:
        raise ValueError("لم يتم العثور على مقاطع ترجمة بتوقيتات SRT")
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(text + "\n", encoding="utf-8-sig")
    return valid

def validate_ass(source: Path):
    text = source.read_text(encoding="utf-8-sig", errors="replace")
    if "[Events]" not in text or not re.search(r"(?m)^Dialogue:", text):
        raise ValueError("ملف ASS لا يحتوي على أقسام أحداث وترجمات صحيحة")
    return len(re.findall(r"(?m)^Dialogue:", text))

def normalize_subtitle(source: Path, destination: Path):
    extension = source.suffix.lower()
    if extension == ".srt":
        return normalize_srt(source, destination)
    if extension == ".ass":
        count = validate_ass(source)
        destination.parent.mkdir(parents=True, exist_ok=True)
        # Keep ASS content and styles intact; normalize its encoding for libass.
        text = source.read_text(encoding="utf-8-sig", errors="strict")
        destination.write_text(text, encoding="utf-8-sig", newline="\n")
        return count
    raise ValueError("الامتدادات المدعومة للترجمة هي SRT وASS")
