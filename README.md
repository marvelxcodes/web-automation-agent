# Website Automation Agent

An autonomous, AI-driven browser agent that interacts with live websites. Powered by **Playwright** and **LangGraph**, it navigates URLs, analyzes page structure, scrolls, fills forms, and clicks elements based on natural language prompts.

## Features

- **Autonomous browsing** — controls Chromium via Playwright to fulfill tasks
- **Smart DOM analysis** — `getPageState` extracts visible interactive elements for the LLM
- **ReAct agent loop** — OBSERVE → DECIDE → ACT → OBSERVE (one tool per turn)
- **Multiple LLM providers** — NVIDIA Llama, Google Gemini, or OpenAI
- **Query enhancement** — rewrites your prompt into a concise actionable task
- **Persistent memory** — LangGraph checkpointing across turns in a session
- **Rich CLI** — interactive terminal with live tool-call feedback

## Technologies

- Python 3.10+
- Playwright — browser automation
- LangChain + LangGraph — ReAct agent, tool calling, memory
- python-dotenv — configuration

## Prerequisites

- Python 3.10+
- **One** API key:
  - `NVIDIA_API_KEY` (Llama 3.1 70b)
  - `GOOGLE_API_KEY` (Gemini 2.0 Flash)
  - `OPENAI_API_KEY` (GPT-4o-mini etc.)

## Setup

```bash
cd "web automation agent"
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
PLAYWRIGHT_BROWSERS_PATH=".playwright-browsers" playwright install chromium
cp .env.example .env
# Edit .env and add your API key
```

## Usage

### Interactive AI agent (main mode)

```bash
python main.py
```

Then type commands like:

- *"Go to google.com and search for LangChain"*
- *"Open the shadcn React Hook Form docs and fill the Name and Description fields"*
- *"Go to amazon and search for shoes"*

Type `exit` to quit. The browser stays open between commands.

### College assignment demo (no AI)

```bash
python main.py --assignment
```

Runs the scripted shadcn form-fill task for your viva.

## Available Tools

| Tool | Description |
|------|-------------|
| `navigateToUrl` | Navigate to a URL |
| `getPageState` | Dump URL, title, scroll info, and visible interactive elements |
| `scrollDown` | Scroll vertically |
| `fillInput` | Type into an input/textarea by CSS selector |
| `clickElement` | Click by CSS selector |
| `clickOnScreen` | Click at x,y coordinates |
| `doubleClick` | Double-click by selector |
| `pressKey` | Press Enter, Tab, Escape, etc. |
| `takeScreenshot` | Save viewport screenshot |
| `wait` | Pause for N milliseconds |
| `waitForHuman` | Pause for you to solve CAPTCHA/blockers manually |

## CAPTCHA handling

Google and other sites often show bot checks to automated browsers. When detected, the agent will:

1. Flag it in `getPageState` under `blockers`
2. Call `waitForHuman` — **you solve the CAPTCHA in the browser window**
3. Resume the task once the blocker clears

The session only closes when you type `exit` — pressing Enter on an empty line no longer quits.

## How it works

```
User prompt
    ↓
Query enhancement (LLM rewrites to clear task)
    ↓
LangGraph ReAct agent
    ↓
getPageState → read DOM → pick ONE tool → execute → repeat
    ↓
Final summary
```

The agent **never guesses selectors** — it reads them from `getPageState` output before every action.

## Configuration

| Variable | Description |
|----------|-------------|
| `HEADLESS` | `false` = visible browser (default) |
| `NVIDIA_API_KEY` | NVIDIA NIM API key (highest priority) |
| `NVIDIA_MODEL` | Default: `meta/llama-3.3-70b-instruct` |
| `NVIDIA_BASE_URL` | Default: `https://integrate.api.nvidia.com/v1` |
| `NVIDIA_TEMPERATURE` | Default: `0` |
| `GOOGLE_API_KEY` | Google Gemini API |
| `OPENAI_API_KEY` | OpenAI API |
| `OPENAI_MODEL` | Default: `gpt-4o-mini` |
| `TARGET_URL` | Used by `--assignment` mode |

## Project Structure

```
web automation agent/
├── main.py                 # Interactive agent loop
├── config.py
├── agent/
│   ├── react_agent.py      # LangGraph agent + model setup
│   ├── langchain_tools.py  # Tool definitions
│   ├── system_prompt.py    # Agent instructions
│   └── assignment.py       # Scripted viva demo
├── tools/
│   └── browser_tools.py    # Playwright browser layer
└── cli/
    └── ui.py               # Terminal UI
```

## License

Educational project for Assignment 04.
