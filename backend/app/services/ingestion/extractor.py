import logging, re
from pathlib import Path
from app.models.document import DocumentType

logger = logging.getLogger(__name__)


class TextExtractor:
    async def extract(self, file_path: str, doc_type: DocumentType) -> str:
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")
        extractors = {
            DocumentType.PDF: self._extract_pdf,
            DocumentType.TXT: self._extract_txt,
            DocumentType.DOCX: self._extract_docx,
            DocumentType.MD: self._extract_md,
        }
        text = await extractors.get(doc_type, self._extract_txt)(str(path))
        return self._clean(text)

    async def _extract_pdf(self, path: str) -> str:
        try:
            import pypdf
            parts = []
            with open(path, "rb") as f:
                for page in pypdf.PdfReader(f).pages:
                    parts.append(page.extract_text() or "")
            text = "\n\n".join(parts)
            if len(text.strip()) < 100:
                return await self._extract_pdf_plumber(path)
            return text
        except Exception:
            return await self._extract_pdf_plumber(path)

    async def _extract_pdf_plumber(self, path: str) -> str:
        import pdfplumber
        with pdfplumber.open(path) as pdf:
            return "\n\n".join(p.extract_text() or "" for p in pdf.pages)

    async def _extract_txt(self, path: str) -> str:
        for enc in ["utf-8", "utf-8-sig", "latin-1", "cp1252"]:
            try:
                with open(path, "r", encoding=enc) as f:
                    return f.read()
            except UnicodeDecodeError:
                continue
        raise ValueError(f"Cannot decode {path}")

    async def _extract_docx(self, path: str) -> str:
        from docx import Document
        doc = Document(path)
        parts = [p.text for p in doc.paragraphs if p.text.strip()]
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join(c.text.strip() for c in row.cells)
                if row_text.strip():
                    parts.append(row_text)
        return "\n\n".join(parts)

    async def _extract_md(self, path: str) -> str:
        with open(path, "r", encoding="utf-8") as f:
            text = f.read()
        text = re.sub(r"```[\s\S]*?```", "", text)
        text = re.sub(r"`[^`]+`", "", text)
        text = re.sub(r"^#{1,6}\s+", "", text, flags=re.MULTILINE)
        text = re.sub(r"\*{1,3}([^*]+)\*{1,3}", r"\1", text)
        text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
        return text

    def _clean(self, text: str) -> str:
        text = re.sub(r"\n{3,}", "\n\n", text)
        text = re.sub(r" {2,}", " ", text)
        return "\n".join(l.strip() for l in text.splitlines()).strip()
