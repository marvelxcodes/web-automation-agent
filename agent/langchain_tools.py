"""LangChain tool definitions bound to the browser."""

from __future__ import annotations

import json

from langchain_core.tools import tool

from tools import browser_tools as browser


@tool
async def navigateToUrl(url: str) -> str:
    """Navigate the browser to a given URL and wait for the page to load."""
    await browser.navigate_to_url(url)
    return f"Navigated to {url}"


@tool
async def getPageState() -> str:
    """Returns the current browser state as JSON: URL, title, scroll info, blocker/captcha detection, and visible interactive elements. Always call this before clicking or filling. If blockers.has_blocker is true, call waitForHuman."""
    state = await browser.get_page_state()
    return json.dumps(state, indent=2)


@tool
async def scrollDown(amount: int) -> str:
    """Scroll the page vertically. Positive = down, negative = up. If an element is not visible, scroll then call getPageState again."""
    await browser.scroll_down(amount)
    return f"Scrolled by {amount}px"


@tool
async def fillInput(selector: str, text: str) -> str:
    """Fill a text input or textarea (does NOT submit). For search bars, prefer searchInput instead."""
    await browser.fill_input(selector, text)
    return f'Filled "{selector}" with "{text}"'


@tool
async def searchInput(selector: str, text: str) -> str:
    """Fill a site search box AND press Enter to submit. Use for product/site search (e.g. Myntra, Amazon, Google)."""
    await browser.search_input(selector, text)
    return (
        f'Searched for "{text}" (filled + Enter). '
        "Call getPageState to see results, click a product, then add to cart."
    )


@tool
async def clickByText(text: str) -> str:
    """Click a button or link by its visible label (e.g. 'Add to Bag', 'Search', 'Submit'). Use when getPageState shows text but no reliable #id."""
    await browser.click_by_text(text)
    return f'Clicked element with text "{text}"'


@tool
async def clickElement(selector: str) -> str:
    """Click an element using a CSS selector. Use getPageState first to discover available selectors."""
    await browser.click_element(selector)
    return f'Clicked "{selector}"'


@tool
async def clickOnScreen(x: float, y: float) -> str:
    """Click at absolute screen coordinates (x, y). Use when you have exact pixel positions."""
    await browser.click_on_screen(x, y)
    return f"Clicked at ({x}, {y})"


@tool
async def doubleClick(selector: str) -> str:
    """Double-click an element using a CSS selector."""
    await browser.double_click(selector)
    return f'Double-clicked "{selector}"'


@tool
async def takeScreenshot() -> str:
    """Capture the current visible browser viewport and save it to disk. Returns the file path."""
    path = await browser.take_screenshot()
    return f"Screenshot saved to {path}"


@tool
async def wait(ms: int = 1000) -> str:
    """Pause execution for a given number of milliseconds. Use after navigation or async loading."""
    await browser.wait_ms(ms)
    return f"Waited {ms}ms"


@tool
async def pressKey(key: str) -> str:
    """Press a keyboard key. After filling a search box, use Enter to submit. Keys: Enter, Escape, Tab, ArrowDown, ArrowUp, ArrowLeft, ArrowRight, Backspace, Delete, Space."""
    await browser.press_key(key)
    return f"Pressed {key}"


@tool
async def waitForHuman(seconds: int = 120) -> str:
    """Pause automation and wait for the user to manually solve a CAPTCHA, bot check, or login wall in the browser. Use when getPageState shows blockers.has_blocker is true. Default wait is 120 seconds."""
    return await browser.wait_for_human(seconds)


@tool
async def evaluateScript(expression: str, selector: str | None = None) -> str:
    """Inject a custom JavaScript query and return the result as JSON.

    Use this when getPageState does not surface the data you need (prices,
    href targets, data-* attributes, computed text, lists of items, etc.).

    Two modes:
    1. Page scope (no selector) — `expression` is a JS expression evaluated at
       the document level. Example:
         expression: "document.title"
         expression: "Array.from(document.querySelectorAll('.product')).map(p => ({title: p.querySelector('h2')?.innerText, price: p.querySelector('.price')?.innerText}))"

    2. Per-element (with selector) — expression is evaluated for each matched
       element with `el` bound to the node. Returns a list of results. Example:
         selector: ".product-card", expression: "{title: el.querySelector('h2')?.innerText, href: el.querySelector('a')?.href}"
         selector: "#price", expression: "el.innerText"

    The expression must be a single JS expression. For multi-statement logic
    wrap in an IIFE: "(() => { const x = ...; return x; })()".
    """
    result = await browser.evaluate_script(expression, selector)
    return json.dumps(result, indent=2, default=str)


ALL_TOOLS = [
    navigateToUrl,
    getPageState,
    scrollDown,
    searchInput,
    fillInput,
    clickElement,
    clickByText,
    clickOnScreen,
    doubleClick,
    takeScreenshot,
    wait,
    waitForHuman,
    pressKey,
    evaluateScript,
]
