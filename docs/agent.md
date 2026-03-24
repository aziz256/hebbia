# Agent System

The agent is the core intelligence of Matrix. For each cell (document × question pair), an autonomous agent reads the document using tools and produces a structured answer with citations.

## Overview

The agent is implemented as an **agentic loop** (`backend/app/agent/loop.py`) that:

1. Builds a prompt describing the question and expected output format
2. Calls Claude with a set of document tools
3. Executes each tool call and feeds results back to Claude
4. Repeats until Claude produces a final answer or the tool call budget is exhausted
5. Streams each step to the frontend in real-time via Redis pub/sub

The model used is configurable via `AGENT_MODEL` (default: `claude-opus-4-6`).

---

## Agentic Loop (`backend/app/agent/loop.py`)

### Entry Point

```python
async def run_agent(
    question: Question,
    doc_bytes: bytes,
    doc_name: str,
    cell_id: str,
    redis_client,
) -> AsyncGenerator[AgentEvent, None]:
```

Yields `AgentEvent` objects (THINK, TOOL_CALL, OBSERVATION, SYNTHESIS, DONE, ERROR) while processing.

### Loop Flow

```
Initialize AgentTools(doc_bytes)
Build system_prompt + user_prompt
messages = [{"role": "user", "content": user_prompt}]

LOOP (max budget iterations):
  response = claude.messages.create(
    model=AGENT_MODEL,
    system=system_prompt,
    messages=messages,
    tools=TOOL_DEFINITIONS,
    max_tokens=4096
  )

  IF response has text content:
    yield THINK event with text

  IF response has tool_use blocks:
    FOR each tool_call:
      yield TOOL_CALL event
      result = execute_tool(tool_call.name, tool_call.input)
      yield OBSERVATION event with result summary
      append tool_result to messages

  IF no tool_use (stop_reason == "end_turn"):
    parse JSON from response text
    yield SYNTHESIS + DONE events with structured result
    BREAK

IF budget exhausted:
  yield DONE with status="not_found"
```

### Tool Budget

Each question has a `budget` field (default: 5) controlling the maximum number of tool calls. This prevents runaway agents on complex documents and controls API costs.

---

## Document Tools (`backend/app/agent/tools.py`)

The `AgentTools` class wraps `DocumentParser` and tracks tool call count.

### Tool Definitions (passed to Claude API)

#### `grep`
Search the entire document for a keyword or phrase.

```json
{
  "name": "grep",
  "description": "Search all pages for a keyword or phrase. Returns matching pages with context.",
  "input_schema": {
    "type": "object",
    "properties": {
      "query": { "type": "string", "description": "Keyword or phrase to search for" }
    },
    "required": ["query"]
  }
}
```

**Returns:** List of hits with page number, match count, and ±200-character context snippets.

**Best for:** Finding where specific financial metrics appear (e.g., "net revenue", "operating income").

---

#### `goto`
Read the full content of a specific page.

```json
{
  "name": "goto",
  "description": "Read the full text and tables of a specific page.",
  "input_schema": {
    "type": "object",
    "properties": {
      "page": { "type": "integer", "description": "Page number (1-indexed)" }
    },
    "required": ["page"]
  }
}
```

**Returns:** Full text content + structured tables from the page.

**Best for:** Reading a page identified by `grep` or `get_toc`.

---

#### `get_toc`
Get the document's table of contents.

```json
{
  "name": "get_toc",
  "description": "Get the table of contents of the document.",
  "input_schema": { "type": "object", "properties": {} }
}
```

**Returns:** List of `{title, page}` entries.

**Best for:** Orienting to large documents; finding the right section before drilling down.

---

#### `get_tables`
Extract structured tables from a specific page.

```json
{
  "name": "get_tables",
  "description": "Extract all tables from a specific page as structured data.",
  "input_schema": {
    "type": "object",
    "properties": {
      "page": { "type": "integer" }
    },
    "required": ["page"]
  }
}
```

**Returns:** Array of tables, each with `headers` and `rows` arrays.

**Best for:** Financial statement pages with tabular data (income statements, balance sheets).

---

#### `get_page_range`
Get text for a range of pages.

```json
{
  "name": "get_page_range",
  "description": "Get text content for a range of pages.",
  "input_schema": {
    "type": "object",
    "properties": {
      "start": { "type": "integer", "description": "Start page (1-indexed, inclusive)" },
      "end": { "type": "integer", "description": "End page (1-indexed, inclusive)" }
    },
    "required": ["start", "end"]
  }
}
```

**Returns:** Array of page objects with text and tables.

**Best for:** Reading a known section spanning multiple pages.

---

## Prompts (`backend/app/agent/prompts.py`)

### System Prompt

The system prompt establishes the agent as a **financial document analyst** with strict rules:

- Extract precise financial figures with citations
- Always cite the exact page number and quoted passage
- Never hallucinate or infer beyond what the document states
- If information is not found after exhausting tools, report NOT_FOUND
- Use tool strategy: grep first for keywords → use get_toc for orientation → goto specific pages → get_tables for structured data

### User Prompt

Built dynamically per cell with:

```
Document: {doc_name}
Question: {question.label}
Expected format: {question.expected_format}
Domain context: {question.domain_context}

Answer the question by analyzing the document using available tools.
Return your final answer as JSON with this structure:
{
  "status": "resolved" | "not_found",
  "value": "<extracted value>",
  "label": "<short label>",
  "page": <page number>,
  "excerpt": "<quoted passage>",
  "highlight": "<key phrase>",
  "confidence": "LOW" | "MEDIUM" | "HIGH",
  "change": <numeric change vs prior period or null>,
  "direction": "up" | "down" | "neutral"
}
```

---

## Agent Events (SSE)

Events are published to Redis channel `cell:{cell_id}` and streamed to the frontend via SSE.

```python
@dataclass
class AgentEvent:
    type: str          # THINK | TOOL_CALL | OBSERVATION | SYNTHESIS | DONE | ERROR
    text: str = ""
    tool: str = ""
    params: dict = {}
    result_summary: str = ""
    # DONE-specific fields:
    value: str = ""
    confidence: str = ""
    page: int = None
    excerpt: str = ""
    highlight: str = ""
    change: float = None
    direction: str = ""
    label: str = ""
    status: str = ""   # "resolved" | "not_found"
```

---

## Recommended Tool Usage Strategy

The system prompt guides Claude to use tools efficiently:

1. **Start with `get_toc`** — Get document orientation on first call
2. **Use `grep`** — Search for relevant keywords before reading full pages
3. **Use `goto` or `get_tables`** — Read specific pages identified by grep/toc
4. **Use `get_page_range`** — When a section spans multiple pages
5. **Synthesize** — Formulate final answer from accumulated evidence

This strategy minimizes tool calls (staying within budget) while maximizing information quality.

---

## Error Handling

| Scenario | Behavior |
|----------|---------|
| Budget exhausted | Agent yields DONE with `status: "not_found"` |
| Tool call fails | Error result fed back to Claude; agent may retry with different approach |
| Claude returns invalid JSON | Worker catches exception, updates cell with `status: "error"` |
| API rate limit / timeout | Worker catches exception, cell status set to `error` with message |
