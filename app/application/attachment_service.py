import io
from pathlib import Path
from uuid import uuid4

from pypdf import PdfReader

from app.infrastructure.settings import Settings


class AttachmentService:
    def __init__(self, settings: Settings):
        self.settings = settings

    def save(self, filename: str, content: bytes) -> tuple[str, str]:
        safe_name = Path(filename).name
        suffix = Path(safe_name).suffix.lower()
        if suffix not in {".txt", ".pdf"}:
            raise ValueError("Only TXT and PDF attachments are supported")
        if len(content) > self.settings.max_upload_bytes:
            raise ValueError("Attachment exceeds upload size limit")
        if suffix == ".pdf":
            reader = PdfReader(io.BytesIO(content))
            text = "\n".join(page.extract_text() or "" for page in reader.pages)
        else:
            text = content.decode("utf-8-sig")
        text = text.replace("\x00", " ").strip()[:50_000]
        if not text:
            raise ValueError("Attachment does not contain extractable text")

        self.settings.upload_dir.mkdir(parents=True, exist_ok=True)
        stored_name = f"{uuid4()}-{safe_name}"
        path = self.settings.upload_dir / stored_name
        path.write_bytes(content)
        return str(path), text
