import io
from pathlib import Path
from typing import Any

import pdfplumber
import fitz  # pymupdf


class DocumentParser:
    """Parses PDF documents, extracting text by page, tables, and TOC."""

    def __init__(self, file_content: bytes, filename: str):
        self.file_content = file_content
        self.filename = filename
        self.file_type = Path(filename).suffix.lower()

    def get_page_count(self) -> int:
        if self.file_type == ".pdf":
            doc = fitz.open(stream=self.file_content, filetype="pdf")
            count = doc.page_count
            doc.close()
            return count
        return 1

    def get_page_text(self, page_num: int) -> dict[str, Any]:
        """Get text content of a specific page (1-indexed)."""
        if self.file_type != ".pdf":
            return {"page": page_num, "text": "", "tables": []}

        with pdfplumber.open(io.BytesIO(self.file_content)) as pdf:
            if page_num < 1 or page_num > len(pdf.pages):
                return {"page": page_num, "text": "", "tables": []}
            page = pdf.pages[page_num - 1]
            text = page.extract_text() or ""
            tables = page.extract_tables() or []
            return {
                "page": page_num,
                "text": text,
                "tables": [self._normalize_table(t) for t in tables],
                "width": float(page.width),
                "height": float(page.height),
            }

    def get_page_range(self, start: int, end: int) -> list[dict[str, Any]]:
        """Get text for a range of pages."""
        return [self.get_page_text(p) for p in range(start, min(end + 1, self.get_page_count() + 1))]

    def grep(self, query: str) -> list[dict[str, Any]]:
        """Search all pages for a keyword/phrase. Returns hits with context."""
        query_lower = query.lower()
        hits = []

        if self.file_type != ".pdf":
            return hits

        with pdfplumber.open(io.BytesIO(self.file_content)) as pdf:
            for i, page in enumerate(pdf.pages):
                text = page.extract_text() or ""
                if query_lower in text.lower():
                    text_lower = text.lower()
                    pos = 0
                    page_hits = []
                    while True:
                        idx = text_lower.find(query_lower, pos)
                        if idx == -1:
                            break
                        start = max(0, idx - 200)
                        end = min(len(text), idx + len(query) + 200)
                        page_hits.append(text[start:end])
                        pos = idx + 1

                    hits.append({
                        "page": i + 1,
                        "match_count": len(page_hits),
                        "context": page_hits[0] if page_hits else "",
                        "all_contexts": page_hits,
                    })

        return hits

    def get_toc(self) -> dict[str, Any]:
        """Extract table of contents from PDF."""
        if self.file_type != ".pdf":
            return {"entries": []}

        doc = fitz.open(stream=self.file_content, filetype="pdf")
        toc = doc.get_toc()
        doc.close()

        if toc:
            return {
                "entries": [
                    {"level": entry[0], "title": entry[1], "page": entry[2]}
                    for entry in toc
                ]
            }

        # Heuristic: detect large text as headings
        entries = []
        with pdfplumber.open(io.BytesIO(self.file_content)) as pdf:
            for i, page in enumerate(pdf.pages[:20]):
                words = page.extract_words(extra_attrs=["size", "fontname"]) or []
                for word in words:
                    if word.get("size", 0) > 14:
                        entries.append({"level": 1, "title": word["text"], "page": i + 1})

        return {"entries": entries[:50]}

    def get_tables(self, page_num: int) -> list[dict[str, Any]]:
        """Extract structured tables from a page."""
        if self.file_type != ".pdf":
            return []

        with pdfplumber.open(io.BytesIO(self.file_content)) as pdf:
            if page_num < 1 or page_num > len(pdf.pages):
                return []
            page = pdf.pages[page_num - 1]
            tables = page.extract_tables() or []
            return [self._normalize_table(t) for t in tables]

    def _normalize_table(self, raw_table: list) -> dict[str, Any]:
        if not raw_table:
            return {"headers": [], "rows": []}
        headers = [str(cell or "") for cell in raw_table[0]]
        rows = [[str(cell or "") for cell in row] for row in raw_table[1:]]
        return {"headers": headers, "rows": rows}
