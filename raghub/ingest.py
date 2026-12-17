"""Restricted file parsing. No remote URLs, shell execution, or archive extraction."""
from io import BytesIO
from pathlib import Path
import zipfile

MAX_BYTES = 20 * 1024 * 1024
MAX_PAGES = 300
MAX_CHARS = 2_000_000

class DocumentError(ValueError):
    pass

def parse(filename: str, raw: bytes) -> tuple[list[tuple[int, str]], str]:
    if not raw or len(raw) > MAX_BYTES:
        raise DocumentError("الملف فارغ أو يتجاوز 20 ميغابايت.")
    suffix = Path(filename).suffix.lower()
    try:
        if suffix == ".pdf":
            from pypdf import PdfReader
            if not raw.startswith(b"%PDF-"):
                raise DocumentError("محتوى PDF غير صالح.")
            reader = PdfReader(BytesIO(raw))
            if reader.is_encrypted:
                raise DocumentError("ملفات PDF المشفرة غير مدعومة.")
            if len(reader.pages) > MAX_PAGES:
                raise DocumentError("الحد الأقصى 300 صفحة.")
            pages = [(i, p.extract_text() or "") for i, p in enumerate(reader.pages, 1)]
            unit = "page"
        elif suffix == ".docx":
            from docx import Document
            with zipfile.ZipFile(BytesIO(raw)) as z:
                if sum(i.file_size for i in z.infolist()) > 40 * 1024 * 1024:
                    raise DocumentError("حجم DOCX بعد فك الضغط كبير جدًا.")
            doc = Document(BytesIO(raw))
            # DOCX has no reliable rendered page numbers; use source paragraphs.
            texts = [p.text for p in doc.paragraphs]
            texts += [" | ".join(c.text for c in row.cells) for table in doc.tables for row in table.rows]
            pages = [(i, t) for i, t in enumerate(texts, 1)]
            unit = "section"
        elif suffix in {".txt", ".md"}:
            pages = list(enumerate(raw.decode("utf-8-sig").split("\f"), 1))
            unit = "section"
        else:
            raise DocumentError("الأنواع المدعومة: PDF, DOCX, TXT, MD.")
    except DocumentError:
        raise
    except Exception as exc:
        raise DocumentError("تعذر قراءة الملف. تحقق من نوعه وترميزه.") from exc
    if len(pages) > 5000 or sum(len(t) for _, t in pages) > MAX_CHARS:
        raise DocumentError("النص المستخرج يتجاوز حدود المعالجة.")
    if not any(t.strip() for _, t in pages):
        raise DocumentError("لا يوجد نص قابل للاستخراج. ملفات الصور تحتاج OCR خارجيًا.")
    return pages, unit
