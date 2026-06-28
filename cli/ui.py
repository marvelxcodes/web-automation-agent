"""Terminal UI helpers — now with goofy animations."""

from __future__ import annotations

import asyncio
import itertools
import random
import sys
import time

# ANSI color codes
PURPLE = "\033[38;5;141m"
LIGHT_PURPLE = "\033[38;5;183m"
WHITE = "\033[97m"
GRAY = "\033[38;5;245m"
RED = "\033[38;5;210m"
LINE = "\033[38;5;99m"
PINK = "\033[38;5;213m"
YELLOW = "\033[38;5;221m"
CYAN = "\033[38;5;87m"
GREEN = "\033[38;5;120m"
BOLD = "\033[1m"
DIM = "\033[2m"
RESET = "\033[0m"

CLEAR_LINE = "\033[2K\r"
HIDE_CURSOR = "\033[?25l"
SHOW_CURSOR = "\033[?25h"


# ──────────────────────────────────────────────────────────────────────────────
# Goofy animation frame banks
# ──────────────────────────────────────────────────────────────────────────────

SPINNER_FRAMES: dict[str, list[str]] = {
    "dance":    ["♪┌(˘⌣˘)ʃ ", " ♪└(˘⌣˘)┐", "♪ ┌(˘⌣˘)ʃ", " ♪└(˘⌣˘)┐"],
    "shades":   ["(•_•)    ", "( •_•)>  ", "(⌐■_■)   ", "(⌐■_■)!!!"],
    "wiggle":   ["~(˘▾˘~) ", "(~˘▾˘)~ ", " ~(˘▾˘~)", " (~˘▾˘)~"],
    "browser":  ["[ ◉ ◡ ◉ ]", "[ ◉   ◉ ]", "[ -   - ]", "[ ◉   ◉ ]"],
    "hop":      ["(>'-')>  ", " <('-'<) ", "  ^('-')^", " <('-'<) "],
    "yay":      ["\\(•◡•)/  ", " (•◡•)   ", "  \\(•◡•) ", "  /(•◡•)\\"],
    "loadbar":  ["[▱▱▱▱▱]", "[▰▱▱▱▱]", "[▰▰▱▱▱]", "[▰▰▰▱▱]", "[▰▰▰▰▱]", "[▰▰▰▰▰]"],
    "orbit":    ["◐ ", "◓ ", "◑ ", "◒ "],
    "type":     [".  ", ".. ", "...", " ..", "  .", "   "],
}

SPINNER_COLORS = [PURPLE, LIGHT_PURPLE, PINK, CYAN, YELLOW, GREEN]

THINKING_QUIPS = [
    "stirring the algorithm soup",
    "consulting the rubber duck",
    "asking the silicon oracle",
    "doing 4D chess on your behalf",
    "negotiating with the DOM",
    "summoning selectors from the void",
    "compiling vibes",
    "untangling the spaghetti",
    "convincing pixels to cooperate",
    "buffering creative juices",
]

TOOL_QUIPS = [
    "poking the browser",
    "elbows deep in the page",
    "wrangling the DOM",
    "clicking with conviction",
    "scrolling with purpose",
    "computing the next move",
    "channeling the inner Playwright",
]

SUCCESS_BURSTS = ["✦", "✧", "★", "☆", "✿", "❀", "✺", "✹"]


# ──────────────────────────────────────────────────────────────────────────────
# Banner with bounce-in reveal
# ──────────────────────────────────────────────────────────────────────────────

def banner() -> None:
    title_frames = [
        "  ~ Browser Agent ~  ",
        " *~ Browser Agent ~* ",
        "*~* Browser Agent *~*",
    ]
    sys.stdout.write("\n")
    for frame in title_frames:
        sys.stdout.write(f"\r{PURPLE}{BOLD}{frame.center(48)}{RESET}")
        sys.stdout.flush()
        time.sleep(0.08)
    sys.stdout.write("\r")

    print(f"{PURPLE}{BOLD}")
    print("╭──────────────────────────────────────────────╮")
    print("│           ✦  Browser Agent  ✦                │")
    print("│        (⌐■_■) ready to misbehave             │")
    print("╰──────────────────────────────────────────────╯")
    print(RESET)
    print(f"{GRAY}Autonomous Browser Automation{RESET}")
    print(f"{GRAY}Type 'exit' to quit — or just panic Ctrl+C{RESET}\n")


def section(title: str) -> None:
    glyph = random.choice(["✦", "✧", "❖", "✺", "★"])
    print(f"\n{LINE}{'─' * 14} {LIGHT_PURPLE}{glyph} {title} {glyph}{LINE} {'─' * 14}{RESET}")


def success(message: str) -> None:
    burst = random.choice(SUCCESS_BURSTS)
    print(f"{GREEN}{burst} {message}{RESET}")


def info(message: str) -> None:
    print(f"{LIGHT_PURPLE}→ {message}{RESET}")


def error(message: str) -> None:
    print(f"{RED}(╯°□°)╯ {message}{RESET}")


def prompt(text: str) -> str:
    return f"{LIGHT_PURPLE}{BOLD}{text}{RESET}"


# ──────────────────────────────────────────────────────────────────────────────
# Typewriter — staggered character reveal for assistant output
# ──────────────────────────────────────────────────────────────────────────────

def typewriter(text: str, color: str = WHITE, delay: float = 0.006) -> None:
    sys.stdout.write(HIDE_CURSOR)
    try:
        for ch in text:
            sys.stdout.write(f"{color}{ch}{RESET}")
            sys.stdout.flush()
            if ch in ".!?\n":
                time.sleep(delay * 6)
            elif ch == " ":
                time.sleep(delay * 1.5)
            else:
                time.sleep(delay)
        sys.stdout.write("\n")
    finally:
        sys.stdout.write(SHOW_CURSOR)
        sys.stdout.flush()


# ──────────────────────────────────────────────────────────────────────────────
# Async spinner — lives on its own asyncio task
# ──────────────────────────────────────────────────────────────────────────────

class Spinner:
    """A goofy async spinner. Use as `async with` or call start()/stop()."""

    def __init__(
        self,
        message: str,
        style: str | None = None,
        color: str | None = None,
        interval: float = 0.12,
    ) -> None:
        self.message = message
        style = style or random.choice(list(SPINNER_FRAMES.keys()))
        self.frames = SPINNER_FRAMES[style]
        self.color = color or random.choice(SPINNER_COLORS)
        self.interval = interval
        self._task: asyncio.Task | None = None
        self._stop = False

    async def _spin(self) -> None:
        sys.stdout.write(HIDE_CURSOR)
        try:
            for frame in itertools.cycle(self.frames):
                if self._stop:
                    break
                sys.stdout.write(
                    f"{CLEAR_LINE}{self.color}{frame}{RESET} "
                    f"{GRAY}{self.message}{RESET}"
                )
                sys.stdout.flush()
                await asyncio.sleep(self.interval)
        finally:
            sys.stdout.write(CLEAR_LINE + SHOW_CURSOR)
            sys.stdout.flush()

    def start(self) -> None:
        self._stop = False
        self._task = asyncio.create_task(self._spin())

    async def stop(self) -> None:
        self._stop = True
        if self._task:
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None

    async def __aenter__(self) -> "Spinner":
        self.start()
        return self

    async def __aexit__(self, *_exc: object) -> None:
        await self.stop()


def thinking_quip() -> str:
    return random.choice(THINKING_QUIPS) + "..."


def tool_quip(tool_name: str) -> str:
    return f"{tool_name}() — {random.choice(TOOL_QUIPS)}"
