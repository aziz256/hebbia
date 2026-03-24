"""Core agentic loop — resolves a single cell by operating on a raw document."""
import json
import asyncio
from typing import AsyncIterator, Any

import anthropic

from app.config import get_settings
from app.agent.tools import AgentTools
from app.agent.prompts import SYSTEM_PROMPT, build_user_prompt

settings = get_settings()

TOOL_DEFINITIONS = [
    {
        "name": "grep",
        "description": (
            "Scan all pages of the document for a keyword or phrase. "
            "Returns page numbers, match counts, and surrounding context (±200 chars). "
            "Use this first when you know a specific financial term."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "The keyword or phrase to search for"}
            },
            "required": ["query"],
        },
    },
    {
        "name": "goto",
        "description": "Read the full text of a specific page, including tables.",
        "input_schema": {
            "type": "object",
            "properties": {
                "page": {"type": "integer", "description": "Page number (1-indexed)"}
            },
            "required": ["page"],
        },
    },
    {
        "name": "get_toc",
        "description": "Get the document's table of contents and section headings.",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "get_tables",
        "description": "Get structured table objects from a page (headers, rows, cell values).",
        "input_schema": {
            "type": "object",
            "properties": {
                "page": {"type": "integer", "description": "Page number (1-indexed)"}
            },
            "required": ["page"],
        },
    },
    {
        "name": "get_page_range",
        "description": "Get text for a range of pages in one call. Use for multi-page sections.",
        "input_schema": {
            "type": "object",
            "properties": {
                "start": {"type": "integer", "description": "Start page (1-indexed)"},
                "end": {"type": "integer", "description": "End page (1-indexed)"},
            },
            "required": ["start", "end"],
        },
    },
]


async def run_agent(
    doc_content: bytes,
    doc_filename: str,
    doc_id: str,
    question: str,
    budget: int = 5,
    expected_format: str | None = None,
    domain_context: str | None = None,
) -> AsyncIterator[dict[str, Any]]:
    """
    Run the agentic loop for one cell. Yields SSE-compatible step events.
    Final event has type DONE with the cell result.
    """
    tools = AgentTools(doc_content, doc_filename, doc_id)
    client = anthropic.Anthropic(api_key=settings.anthropic_api_key)

    messages: list[dict] = [
        {
            "role": "user",
            "content": build_user_prompt(question, doc_filename, expected_format, domain_context),
        }
    ]

    step_index = 0

    yield {
        "type": "THINK",
        "text": f"Analyzing '{doc_filename}' for: {question}",
        "step_index": step_index,
    }
    step_index += 1

    while tools.call_count < budget:
        response = await asyncio.to_thread(
            client.messages.create,
            model=settings.agent_model,
            max_tokens=4096,
            system=SYSTEM_PROMPT,
            tools=TOOL_DEFINITIONS,
            messages=messages,
        )

        # Collect assistant content for this turn
        assistant_content = []
        tool_call_block = None

        for block in response.content:
            if block.type == "text" and block.text.strip():
                yield {
                    "type": "THINK",
                    "text": block.text,
                    "step_index": step_index,
                }
                step_index += 1
                assistant_content.append({"type": "text", "text": block.text})

            elif block.type == "tool_use":
                tool_call_block = block
                assistant_content.append({
                    "type": "tool_use",
                    "id": block.id,
                    "name": block.name,
                    "input": block.input,
                })

        if tool_call_block:
            tool_name = tool_call_block.name
            tool_params = tool_call_block.input

            yield {
                "type": "TOOL_CALL",
                "text": f"Calling {tool_name}({json.dumps(tool_params)})",
                "tool": tool_name,
                "params": tool_params,
                "step_index": step_index,
            }
            step_index += 1

            tool_result = _execute_tool(tools, tool_name, tool_params)
            result_summary = _summarize_result(tool_name, tool_result)

            yield {
                "type": "OBSERVATION",
                "text": result_summary,
                "tool": tool_name,
                "result_summary": result_summary,
                "step_index": step_index,
            }
            step_index += 1

            messages.append({"role": "assistant", "content": assistant_content})
            messages.append({
                "role": "user",
                "content": [
                    {
                        "type": "tool_result",
                        "tool_use_id": tool_call_block.id,
                        "content": json.dumps(tool_result),
                    }
                ],
            })

        else:
            # No tool call — model is synthesizing final answer
            final_text = next(
                (b.text for b in response.content if b.type == "text"), ""
            )
            yield {
                "type": "SYNTHESIS",
                "text": final_text,
                "step_index": step_index,
            }
            step_index += 1

            result = _parse_final_answer(final_text)
            yield {"type": "DONE", "result": result, "step_index": step_index}
            return

    # Budget exhausted — force synthesis
    yield {
        "type": "DONE",
        "result": {
            "status": "NOT_FOUND",
            "reason": f"Tool budget of {budget} calls exhausted without finding answer",
        },
        "step_index": step_index,
    }


def _execute_tool(tools: AgentTools, name: str, params: dict) -> Any:
    if name == "grep":
        results = tools.grep(params["query"])
        return [{"page": h.page, "context": h.context, "match_count": h.match_count} for h in results]
    elif name == "goto":
        result = tools.goto(params["page"])
        return {"page": result.page, "text": result.text, "tables": result.tables}
    elif name == "get_toc":
        result = tools.get_toc()
        return {"entries": result.entries}
    elif name == "get_tables":
        return tools.get_tables(params["page"])
    elif name == "get_page_range":
        results = tools.get_page_range(params["start"], params["end"])
        return [{"page": r.page, "text": r.text, "tables": r.tables} for r in results]
    return {}


def _summarize_result(tool_name: str, result: Any) -> str:
    if tool_name == "grep":
        if not result:
            return "No matches found"
        pages = ", ".join(f"p.{r['page']} ({r['match_count']} hit(s))" for r in result[:5])
        return f"Found {len(result)} page(s) with matches: {pages}"
    elif tool_name == "goto":
        preview = (result.get("text", "")[:200] + "...") if result.get("text") else "No text"
        return f"Page {result.get('page')}: {preview}"
    elif tool_name == "get_toc":
        return f"TOC: {len(result.get('entries', []))} entries"
    elif tool_name == "get_tables":
        return f"{len(result)} table(s) found on page"
    elif tool_name == "get_page_range":
        return f"Retrieved {len(result)} page(s)"
    return str(result)[:200]


def _parse_final_answer(text: str) -> dict:
    """Extract JSON from the model's final response."""
    start = text.find("{")
    end = text.rfind("}") + 1
    if start >= 0 and end > start:
        try:
            return json.loads(text[start:end])
        except json.JSONDecodeError:
            pass
    return {"value": text.strip(), "confidence": "LOW", "page": None, "excerpt": None}
