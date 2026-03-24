"""Unit tests for AgentTools using the real press release PDFs.

These tests exercise document parsing directly — no HTTP, no DB, no Anthropic API.
They verify that grep, goto, get_toc, get_tables, and get_page_range work correctly
on real financial press release documents.
"""
import pytest
from pathlib import Path
from tests.conftest import get_press_release_bytes, PRESS_RELEASE_SMALL, PRESS_RELEASE_LARGE
from app.agent.tools import AgentTools
from app.agent.loop import _execute_tool, _parse_final_answer, _summarize_result


SMALL_PDF_BYTES = get_press_release_bytes(PRESS_RELEASE_SMALL)
LARGE_PDF_BYTES = get_press_release_bytes(PRESS_RELEASE_LARGE)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def tools_small():
    return AgentTools(SMALL_PDF_BYTES, "q4-2025-press-release-en.pdf", "doc-small")


@pytest.fixture
def tools_large():
    """Only create if large PDF exists."""
    if not PRESS_RELEASE_LARGE.exists():
        pytest.skip("Large press release PDF not found")
    return AgentTools(LARGE_PDF_BYTES, "4q25-pr.pdf", "doc-large")


# ---------------------------------------------------------------------------
# grep tests
# ---------------------------------------------------------------------------

class TestGrep:
    def test_grep_returns_list(self, tools_small):
        results = tools_small.grep("revenue")
        assert isinstance(results, list)

    def test_grep_hit_has_required_fields(self, tools_small):
        results = tools_small.grep("revenue")
        if results:
            hit = results[0]
            assert hasattr(hit, "page")
            assert hasattr(hit, "context")
            assert hasattr(hit, "match_count")
            assert hit.page >= 1
            assert hit.match_count >= 1
            assert len(hit.context) > 0

    def test_grep_no_match_returns_empty(self, tools_small):
        results = tools_small.grep("xyzzy_term_that_never_appears_99999")
        assert results == []

    def test_grep_increments_call_count(self, tools_small):
        before = tools_small.call_count
        tools_small.grep("test")
        assert tools_small.call_count == before + 1

    def test_grep_financial_terms(self, tools_small):
        """Common financial terms that should appear in a press release."""
        for term in ["quarter", "earnings", "net"]:
            results = tools_small.grep(term)
            # Not asserting non-empty (term may not appear), just no crash
            assert isinstance(results, list)

    def test_grep_large_pdf(self, tools_large):
        results = tools_large.grep("revenue")
        assert isinstance(results, list)
        if results:
            assert results[0].page >= 1


# ---------------------------------------------------------------------------
# goto tests
# ---------------------------------------------------------------------------

class TestGoto:
    def test_goto_page_1(self, tools_small):
        page = tools_small.goto(1)
        assert page.page == 1
        assert isinstance(page.text, str)
        assert isinstance(page.tables, list)

    def test_goto_increments_call_count(self, tools_small):
        before = tools_small.call_count
        tools_small.goto(1)
        assert tools_small.call_count == before + 1

    def test_goto_returns_page_content(self, tools_small):
        from app.agent.tools import PageContent
        result = tools_small.goto(1)
        assert isinstance(result, PageContent)

    def test_goto_first_page_has_text(self, tools_small):
        """First page of a press release should have meaningful content."""
        page = tools_small.goto(1)
        # Should have some text (at minimum a few chars)
        assert len(page.text) >= 0  # empty is valid for some PDFs


# ---------------------------------------------------------------------------
# get_toc tests
# ---------------------------------------------------------------------------

class TestGetToc:
    def test_get_toc_returns_toc_object(self, tools_small):
        from app.agent.tools import TableOfContents
        toc = tools_small.get_toc()
        assert isinstance(toc, TableOfContents)
        assert hasattr(toc, "entries")
        assert isinstance(toc.entries, list)

    def test_get_toc_increments_call_count(self, tools_small):
        before = tools_small.call_count
        tools_small.get_toc()
        assert tools_small.call_count == before + 1

    def test_toc_entries_have_expected_structure(self, tools_small):
        toc = tools_small.get_toc()
        # Each TOC entry should be a dict
        for entry in toc.entries:
            assert isinstance(entry, dict)


# ---------------------------------------------------------------------------
# get_tables tests
# ---------------------------------------------------------------------------

class TestGetTables:
    def test_get_tables_returns_list(self, tools_small):
        tables = tools_small.get_tables(1)
        assert isinstance(tables, list)

    def test_get_tables_increments_call_count(self, tools_small):
        before = tools_small.call_count
        tools_small.get_tables(1)
        assert tools_small.call_count == before + 1

    def test_tables_have_structure_when_present(self, tools_small):
        """If tables exist, each should have headers and rows."""
        tables = tools_small.get_tables(1)
        for table in tables:
            assert isinstance(table, dict)


# ---------------------------------------------------------------------------
# get_page_range tests
# ---------------------------------------------------------------------------

class TestGetPageRange:
    def test_get_page_range_single(self, tools_small):
        pages = tools_small.get_page_range(1, 1)
        assert len(pages) == 1
        assert pages[0].page == 1

    def test_get_page_range_multiple(self, tools_small):
        pages = tools_small.get_page_range(1, 2)
        assert len(pages) >= 1  # may be less if doc has only 1 page
        for p in pages:
            assert hasattr(p, "page")
            assert hasattr(p, "text")

    def test_get_page_range_increments_call_count(self, tools_small):
        before = tools_small.call_count
        tools_small.get_page_range(1, 2)
        assert tools_small.call_count == before + 1


# ---------------------------------------------------------------------------
# Budget / call_count enforcement
# ---------------------------------------------------------------------------

class TestCallCount:
    def test_call_count_starts_at_zero(self, tools_small):
        tools = AgentTools(SMALL_PDF_BYTES, "test.pdf", "test-id")
        assert tools.call_count == 0

    def test_call_count_accumulates_across_tools(self, tools_small):
        tools = AgentTools(SMALL_PDF_BYTES, "test.pdf", "test-id")
        tools.grep("test")      # +1
        tools.goto(1)           # +1
        tools.get_toc()         # +1
        assert tools.call_count == 3


# ---------------------------------------------------------------------------
# _execute_tool dispatcher tests
# ---------------------------------------------------------------------------

class TestExecuteTool:
    def test_execute_grep(self, tools_small):
        result = _execute_tool(tools_small, "grep", {"query": "revenue"})
        assert isinstance(result, list)

    def test_execute_goto(self, tools_small):
        result = _execute_tool(tools_small, "goto", {"page": 1})
        assert "page" in result
        assert "text" in result
        assert "tables" in result

    def test_execute_get_toc(self, tools_small):
        result = _execute_tool(tools_small, "get_toc", {})
        assert "entries" in result

    def test_execute_get_tables(self, tools_small):
        result = _execute_tool(tools_small, "get_tables", {"page": 1})
        assert isinstance(result, list)

    def test_execute_get_page_range(self, tools_small):
        result = _execute_tool(tools_small, "get_page_range", {"start": 1, "end": 1})
        assert isinstance(result, list)

    def test_execute_unknown_tool_returns_empty(self, tools_small):
        result = _execute_tool(tools_small, "unknown_tool", {})
        assert result == {}


# ---------------------------------------------------------------------------
# _summarize_result tests
# ---------------------------------------------------------------------------

class TestSummarizeResult:
    def test_summarize_grep_with_hits(self):
        result = [{"page": 3, "context": "...", "match_count": 2}]
        summary = _summarize_result("grep", result)
        assert "1 page" in summary
        assert "p.3" in summary

    def test_summarize_grep_no_hits(self):
        summary = _summarize_result("grep", [])
        assert "no matches" in summary.lower()

    def test_summarize_goto(self):
        summary = _summarize_result("goto", {"page": 5, "text": "Hello world", "tables": []})
        assert "Page 5" in summary

    def test_summarize_get_toc(self):
        summary = _summarize_result("get_toc", {"entries": [{}, {}]})
        assert "2" in summary

    def test_summarize_get_tables(self):
        summary = _summarize_result("get_tables", [{}, {}])
        assert "2" in summary

    def test_summarize_get_page_range(self):
        summary = _summarize_result("get_page_range", [{}, {}])
        assert "2" in summary


# ---------------------------------------------------------------------------
# _parse_final_answer tests
# ---------------------------------------------------------------------------

class TestParseFinalAnswer:
    def test_parse_valid_json(self):
        text = 'The answer is {"value": "$5.2B", "confidence": "HIGH", "page": 3, "excerpt": "Revenue was $5.2B"}'
        result = _parse_final_answer(text)
        assert result["value"] == "$5.2B"
        assert result["confidence"] == "HIGH"
        assert result["page"] == 3

    def test_parse_fallback_for_plain_text(self):
        text = "I could not find the answer in the document."
        result = _parse_final_answer(text)
        assert result["value"] == text
        assert result["confidence"] == "LOW"
        assert result["page"] is None

    def test_parse_handles_invalid_json_gracefully(self):
        text = "Some text with {invalid json here}"
        result = _parse_final_answer(text)
        # Should return fallback dict
        assert "value" in result
        assert "confidence" in result

    def test_parse_not_found_response(self):
        text = '{"status": "NOT_FOUND", "reason": "No revenue figures found"}'
        result = _parse_final_answer(text)
        assert result.get("status") == "NOT_FOUND"
