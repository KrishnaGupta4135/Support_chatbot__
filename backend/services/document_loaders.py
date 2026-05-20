"""Load text from a variety of document types.

Supported: pdf (text + OCR fallback), docx, txt, md, csv, xlsx.
OCR uses pytesseract — the tesseract binary must be installed on the host.
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from app.logger import get_logger

logger = get_logger("services.document_loaders")


def _load_pdf(path: Path) -> str:
    try:
        import pdfplumber

        text_parts: list[str] = []
        with pdfplumber.open(str(path)) as pdf:
            for page in pdf.pages:
                t = page.extract_text() or ""
                if t.strip():
                    text_parts.append(t)
        text = "\n".join(text_parts).strip()
        if text:
            return text
    except Exception as exc:  # noqa: BLE001
        logger.warning("pdfplumber failed on %s: %s", path, exc)

    # Last-resort OCR — slow.
    try:
        import pytesseract
        from pdf2image import convert_from_path  # type: ignore

        text_parts = []
        for img in convert_from_path(str(path)):
            text_parts.append(pytesseract.image_to_string(img))
        return "\n".join(text_parts).strip()
    except Exception as exc:  # noqa: BLE001
        logger.warning("OCR fallback failed on %s: %s", path, exc)
        return ""


def _load_docx(path: Path) -> str:
    from docx import Document

    doc = Document(str(path))
    return "\n".join(p.text for p in doc.paragraphs if p.text and p.text.strip())


def _load_xlsx(path: Path) -> str:
    from openpyxl import load_workbook

    wb = load_workbook(filename=str(path), read_only=True, data_only=True)
    parts: list[str] = []
    for sheet_name in wb.sheetnames:
        ws = wb[sheet_name]
        parts.append(f"### Sheet: {sheet_name}")
        for row in ws.iter_rows(values_only=True):
            parts.append(",".join("" if v is None else str(v) for v in row))
        parts.append("")
    wb.close()
    return "\n".join(parts)


def _load_csv(path: Path) -> str:
    import csv

    rows: list[str] = []
    with open(path, "r", encoding="utf-8", errors="ignore", newline="") as f:
        reader = csv.reader(f)
        for row in reader:
            rows.append(",".join(row))
    return "\n".join(rows)


def _load_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="ignore")


_LOADERS = {
    ".pdf": _load_pdf,
    ".docx": _load_docx,
    ".xlsx": _load_xlsx,
    ".csv": _load_csv,
    ".txt": _load_text,
    ".md": _load_text,
}


def supported_extensions() -> tuple[str, ...]:
    return tuple(_LOADERS.keys())


def load_document_text(path: Path) -> Optional[str]:
    """Return extracted plain text or None if extension is unsupported."""
    suffix = path.suffix.lower()
    loader = _LOADERS.get(suffix)
    if loader is None:
        logger.warning("No loader for extension %s (%s)", suffix, path.name)
        return None
    try:
        return loader(path) or ""
    except Exception as exc:  # noqa: BLE001
        logger.exception("Failed to load %s: %s", path, exc)
        return None
