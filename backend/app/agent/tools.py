"""Agent tool implementations — called by the agent loop."""
from dataclasses import dataclass, field
from typing import Any
from app.services.document_parser import DocumentParser


@dataclass
class Hit:
    page: int
    context: str
    match_count: int


@dataclass
class PageContent:
    page: int
    text: str
    tables: list[dict] = field(default_factory=list)


@dataclass
class TableOfContents:
    entries: list[dict] = field(default_factory=list)


class AgentTools:
    def __init__(self, doc_content: bytes, doc_filename: str, doc_id: str):
        self.parser = DocumentParser(doc_content, doc_filename)
        self.doc_id = doc_id
        self.call_count = 0

    def grep(self, query: str) -> list[Hit]:
        """Scan all pages for keyword. Returns page number + context."""
        self.call_count += 1
        results = self.parser.grep(query)
        return [
            Hit(page=r["page"], context=r["context"], match_count=r["match_count"])
            for r in results
        ]

    def goto(self, page: int) -> PageContent:
        """Get full text of a specific page."""
        self.call_count += 1
        result = self.parser.get_page_text(page)
        return PageContent(page=result["page"], text=result["text"], tables=result["tables"])

    def get_toc(self) -> TableOfContents:
        """Get table of contents."""
        self.call_count += 1
        result = self.parser.get_toc()
        return TableOfContents(entries=result["entries"])

    def get_tables(self, page: int) -> list[dict]:
        """Get structured tables from a page."""
        self.call_count += 1
        return self.parser.get_tables(page)

    def get_page_range(self, start: int, end: int) -> list[PageContent]:
        """Get text for a range of pages."""
        self.call_count += 1
        results = self.parser.get_page_range(start, end)
        return [
            PageContent(page=r["page"], text=r["text"], tables=r["tables"])
            for r in results
        ]
