# Architecture Document

## Overview

This project is a **ReAct-style autonomous browser agent** where an LLM observes the page, picks one tool at a time, executes it, and repeats until the task is done.

```
┌─────────────────────────────────────────────────────────────┐
│                     main.py (CLI Loop)                       │
│  User input → enhance query → stream agent → show result    │
└──────────────────────────┬──────────────────────────────────┘
                           │
┌──────────────────────────▼──────────────────────────────────┐
│              LangGraph create_react_agent                    │
│  System prompt + MemorySaver + tool calling loop            │
└──────┬───────────────────────────────┬──────────────────────┘
       │                               │
┌──────▼────────────┐         ┌─────────▼─────────────────────┐
│  langchain_tools  │         │  LLM (NVIDIA / Gemini / OpenAI)│
│  10 browser tools │         │  One tool call per turn        │
└──────┬────────────┘         └───────────────────────────────┘
       │
┌──────▼──────────────────────────────────────────────────────┐
│              tools/browser_tools.py                          │
│  Singleton Playwright page — navigate, DOM dump, click, fill  │
└─────────────────────────────────────────────────────────────┘
```

## Core Design Decisions

### 1. ReAct loop, not one-shot planning

Unlike a planner that generates all steps upfront, this agent:

1. Calls `getPageState` to read the live DOM
2. Picks **exactly one** tool based on what it sees
3. Executes the tool
4. Observes the result
5. Repeats until done

This approach handles dynamic pages well — search results, lazy-loaded forms, and multi-step flows.

### 2. getPageState as the agent's eyes

`get_page_state()` returns:

- Current URL and title
- Scroll telemetry (`scrollTop`, `scrollHeight`, `clientHeight`)
- Visible interactive elements (`input`, `textarea`, `button`, `a`, `select`) with generated CSS selectors

The LLM is instructed to **only use selectors from this output** — never guess.

### 3. LangGraph + MemorySaver

- `create_react_agent` from LangGraph handles the tool-calling loop
- `MemorySaver` checkpointing preserves conversation context within a session (`thread_id`)

### 4. Multi-provider LLM support

Model priority:

1. `NVIDIA_API_KEY` → Llama 3.1 70b via NVIDIA API
2. `GOOGLE_API_KEY` → Gemini 2.0 Flash
3. `OPENAI_API_KEY` → GPT models

### 5. Query enhancement

Before each task, the user's raw input is rewritten into a concise actionable description (max ~60 words). This reduces ambiguity without changing intent.

### 6. Assignment mode (`--assignment`)

A separate scripted path for the college viva that fills the shadcn form without AI — satisfies the assignment's deterministic demo requirement.

## Agent Workflow

```mermaid
sequenceDiagram
    participant User
    participant CLI as main.py
    participant LLM
    participant Agent as LangGraph ReAct
    participant Browser as Playwright

    User->>CLI: "search for shoes on amazon"
    CLI->>LLM: enhance query
    LLM-->>CLI: concise task description
    CLI->>Agent: HumanMessage(task)
    loop Until task complete
        Agent->>LLM: decide next action
        LLM-->>Agent: one tool call
        Agent->>Browser: e.g. getPageState()
        Browser-->>Agent: JSON with elements
        Agent->>LLM: tool result
    end
    Agent-->>CLI: final summary
    CLI-->>User: display result
```

## Tool Layer

Each LangChain tool in `agent/langchain_tools.py` wraps a function in `tools/browser_tools.py`:

| LangChain Tool | Browser Function |
|----------------|------------------|
| `navigateToUrl` | `navigate_to_url()` |
| `getPageState` | `get_page_state()` |
| `scrollDown` | `scroll_down()` |
| `fillInput` | `fill_input()` |
| `clickElement` | `click_element()` |
| `clickOnScreen` | `click_on_screen()` |
| `doubleClick` | `double_click()` |
| `pressKey` | `press_key()` |
| `takeScreenshot` | `take_screenshot()` |
| `wait` | `wait_ms()` |

## System Prompt Rules (key constraints)

1. **One tool per turn** — never batch multiple actions
2. **Observe after every change** — call `getPageState` after navigate/click/submit/scroll
3. **Never guess selectors** — use only what `getPageState` returns
4. **Scroll-and-find loop** — if element missing, scroll 700px and re-inspect
5. **Search = fill + submit + verify** — typing alone is not enough

## Extensibility

- Add new tools in `langchain_tools.py` + `browser_tools.py`
- Extend `SYSTEM_PROMPT` with new scenario rules
- Swap LLM provider in `react_agent.create_model()`
