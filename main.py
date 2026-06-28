"""Entry point — interactive ReAct browser agent."""

from __future__ import annotations

import argparse
import asyncio
import sys
import uuid

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from config import config

from agent.assignment import run_assignment
from agent.react_agent import create_agent, create_model, enhance_query
from cli import ui
from logger import setup_logging
from tools import browser_tools as browser


def is_exit_command(text: str) -> bool:
    return text.strip().lower() in {"exit", "quit", "q"}


def _tool_name_from_message(msg: AIMessage) -> str | None:
    if not getattr(msg, "tool_calls", None):
        return None
    call = msg.tool_calls[0]
    if isinstance(call, dict):
        return call.get("name")
    return getattr(call, "name", None)


def _tool_name_from_result(msg: ToolMessage) -> str:
    return getattr(msg, "name", None) or "tool"


async def run_interactive_agent(enhance: bool = False) -> int:
    ui.banner()

    model = create_model()
    agent = create_agent(model)

    async with ui.Spinner("warming up the browser", style="browser"):
        await browser.open_browser()
    ui.success("Browser ready — (⌐■_■)")
    ui.info("Type 'exit' to quit.")
    if config.skip_query_enhancement and not enhance:
        ui.info(f"Fast mode: {config.nvidia_model or 'default model'} (no query rewrite)")

    try:
        while True:
            try:
                raw_input = input(ui.prompt("\nUser > ")).strip()
            except (EOFError, KeyboardInterrupt):
                print()
                break

            if is_exit_command(raw_input):
                break
            if not raw_input:
                continue

            if config.skip_query_enhancement and not enhance:
                enhanced = raw_input
            else:
                async with ui.Spinner(ui.thinking_quip(), style="dance"):
                    enhanced = await enhance_query(raw_input, model)
                if enhanced != raw_input:
                    ui.info(f"Task: {enhanced}")

            ui.section("Agent")
            final_content: str | None = None
            turn_id = f"chat-{uuid.uuid4().hex[:8]}"

            tool_spinner: ui.Spinner | None = None

            async def _stop_spinner() -> None:
                nonlocal tool_spinner
                if tool_spinner is not None:
                    await tool_spinner.stop()
                    tool_spinner = None

            try:
                async for chunk in agent.astream(
                    {"messages": [HumanMessage(content=enhanced)]},
                    config={
                        "configurable": {"thread_id": turn_id},
                        "recursion_limit": 50,
                    },
                    stream_mode="updates",
                ):
                    if "agent" in chunk:
                        messages = chunk["agent"].get("messages", [])
                        if not messages:
                            continue
                        msg = messages[-1]
                        if isinstance(msg, AIMessage):
                            tool_name = _tool_name_from_message(msg)
                            if tool_name:
                                await _stop_spinner()
                                tool_spinner = ui.Spinner(
                                    ui.tool_quip(tool_name),
                                    style="shades",
                                )
                                tool_spinner.start()
                            elif msg.content:
                                await _stop_spinner()
                                content = msg.content
                                if isinstance(content, list):
                                    content = " ".join(str(c) for c in content)
                                final_content = str(content)

                    if "tools" in chunk:
                        messages = chunk["tools"].get("messages", [])
                        if messages:
                            tool_msg = messages[-1]
                            name = _tool_name_from_result(tool_msg)
                            await _stop_spinner()
                            if tool_msg.content and "Error" in str(tool_msg.content):
                                ui.error(f"{name} face-planted: {tool_msg.content}")
                            else:
                                ui.success(f"{name} nailed it")
            except Exception as exc:
                await _stop_spinner()
                ui.error(f"Agent step face-planted: {exc}")
                ui.info("Browser stays open — try another command or type 'exit'.")
            finally:
                await _stop_spinner()

            ui.section("Assistant")
            ui.typewriter(final_content or "Action completed. \\(•◡•)/", color=ui.WHITE)
            print(ui.GRAY + "─" * 46 + ui.RESET)

    except Exception as exc:
        ui.error(f"Runtime error: {exc}")
        return 1
    finally:
        ui.section("Shutdown")
        async with ui.Spinner("tucking the browser into bed", style="yay"):
            await browser.close_browser()
        ui.success("Browser closed — bye! (• ᴗ •)ノ")
        print()

    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Autonomous AI browser agent powered by Playwright + LangGraph.",
    )
    parser.add_argument(
        "--assignment",
        action="store_true",
        help="Run the college assignment demo (shadcn form fill, no AI)",
    )
    parser.add_argument(
        "--enhance",
        action="store_true",
        help="Rewrite your prompt via LLM before running (slower but clearer)",
    )
    return parser


async def main() -> int:
    setup_logging()
    args = build_parser().parse_args()

    if args.assignment:
        try:
            await run_assignment()
            return 0
        except Exception as exc:
            print(f"Assignment failed: {exc}", file=sys.stderr)
            return 1

    return await run_interactive_agent(enhance=args.enhance)


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
