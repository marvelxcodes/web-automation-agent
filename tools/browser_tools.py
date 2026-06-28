"""Browser automation layer — singleton Playwright instance."""

from __future__ import annotations

import asyncio
import logging
import re
from datetime import datetime
from typing import Any

from playwright.async_api import Browser, BrowserContext, Locator, Page, Playwright, async_playwright

from config import config

logger = logging.getLogger("automation-agent.browser")

_playwright: Playwright | None = None
_browser: Browser | None = None
_context: BrowserContext | None = None
_page: Page | None = None


def get_page() -> Page:
    if _page is None:
        raise RuntimeError("Browser not open. Call open_browser() first.")
    return _page


async def open_browser() -> Page:
    global _playwright, _browser, _context, _page

    if _page is not None:
        return _page

    logger.info("Opening browser (headless=%s)", config.headless)
    _playwright = await async_playwright().start()
    browser_launcher = getattr(_playwright, config.browser_type)
    _browser = await browser_launcher.launch(
        headless=config.headless,
        slow_mo=config.slow_mo,
        args=["--disable-blink-features=AutomationControlled"],
    )
    _context = await _browser.new_context(
        viewport={"width": 1280, "height": 900},
        user_agent=(
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/122.0.0.0 Safari/537.36"
        ),
    )
    await _context.add_init_script(
        "Object.defineProperty(navigator, 'webdriver', { get: () => undefined });"
    )
    _page = await _context.new_page()
    _page.set_default_timeout(config.default_timeout)
    logger.info("Browser opened")
    return _page


async def close_browser() -> None:
    global _playwright, _browser, _context, _page

    try:
        if _context:
            await _context.close()
        if _browser:
            await _browser.close()
        if _playwright:
            await _playwright.stop()
    except Exception as exc:
        logger.warning("Error closing browser: %s", exc)
    finally:
        _page = None
        _context = None
        _browser = None
        _playwright = None
        logger.info("Browser closed")


async def navigate_to_url(url: str) -> None:
    page = get_page()
    await page.goto(url, wait_until="domcontentloaded")
    try:
        await page.wait_for_load_state("networkidle", timeout=15000)
    except Exception:
        pass
    logger.info("Navigated to %s", url)


async def take_screenshot() -> str:
    page = get_page()
    config.screenshot_dir.mkdir(parents=True, exist_ok=True)
    path = config.screenshot_dir / f"screenshot-{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
    await page.screenshot(path=str(path), full_page=False)
    logger.info("Screenshot saved to %s", path)
    return str(path)


def normalize_selector(selector: str) -> str:
    """Fix LLM-escaped quotes and whitespace in selectors."""
    return selector.strip().replace('\\"', '"').replace("\\'", "'")


def _placeholder_from_css_selector(selector: str) -> str | None:
    """Extract placeholder value from a CSS attribute selector."""
    match = re.search(r'\[placeholder=(["\'])(.+?)\1\]', selector, re.IGNORECASE)
    return match.group(2) if match else None


async def _locator_count(locator: Locator) -> int:
    try:
        return await locator.count()
    except Exception:
        return 0


async def resolve_locator(selector: str, *, single: bool = True) -> Locator:
    """
    Resolve a selector string to a Playwright locator.
    Supports #id, CSS, placeholder:Text, aria-label:Text, and fixes bad escaping.
    """
    page = get_page()
    raw = normalize_selector(selector)

    if raw.startswith("placeholder:"):
        placeholder = raw.removeprefix("placeholder:")
        loc = page.get_by_placeholder(placeholder, exact=False)
        if await _locator_count(loc) > 0:
            return loc.first
        raise RuntimeError(f'No field found with placeholder "{placeholder}"')

    if raw.startswith("aria-label:"):
        label = raw.removeprefix("aria-label:")
        loc = page.get_by_label(label, exact=False)
        if await _locator_count(loc) > 0:
            return loc.first
        loc = page.locator(f'[aria-label="{label}"]')
        if await _locator_count(loc) > 0:
            return loc.first
        raise RuntimeError(f'No field found with aria-label "{label}"')

    # Invalid CSS from LLM — try placeholder / aria fallbacks
    try:
        count = await page.locator(raw).count()
    except Exception as exc:
        placeholder = _placeholder_from_css_selector(raw)
        if placeholder:
            loc = page.get_by_placeholder(placeholder, exact=False)
            if await _locator_count(loc) > 0:
                logger.info('Resolved broken selector via placeholder: "%s"', placeholder)
                return loc.first
        raise RuntimeError(
            f'Invalid selector "{selector}": {exc}. '
            "Use the exact selector string from getPageState (e.g. placeholder:... or #id)."
        ) from exc

    if count == 0:
        placeholder = _placeholder_from_css_selector(raw)
        if placeholder:
            loc = page.get_by_placeholder(placeholder, exact=False)
            if await _locator_count(loc) > 0:
                return loc.first
        raise RuntimeError(
            f'Selector "{selector}" does not exist in the DOM. '
            "Use getPageState to discover valid selectors, or scrollDown to find them."
        )

    if single and count > 1:
        raise RuntimeError(
            f'Selector "{selector}" matches {count} elements. '
            "Use a more specific selector from getPageState."
        )

    return page.locator(raw).first


async def fill_input(selector: str, text: str) -> None:
    locator = await resolve_locator(selector, single=False)
    await locator.scroll_into_view_if_needed()
    await locator.fill(text)
    logger.info('Filled "%s" with "%s"', selector, text)


async def search_input(selector: str, text: str) -> None:
    """Fill a search field and submit with Enter."""
    await fill_input(selector, text)
    await wait_ms(400)
    await press_key("Enter")
    await wait_ms(2500)
    logger.info('Search submitted for "%s"', text)


async def click_by_text(text: str) -> None:
    """Click the first visible button, link, or element containing the given text."""
    page = get_page()
    normalized = text.strip()
    if not normalized:
        raise RuntimeError("click_by_text requires non-empty text.")

    candidates = [
        page.get_by_role("button", name=normalized, exact=False),
        page.get_by_role("link", name=normalized, exact=False),
        page.get_by_text(normalized, exact=False),
    ]
    for loc in candidates:
        if await _locator_count(loc) == 0:
            continue
        target = loc.first
        await target.scroll_into_view_if_needed()
        await target.click()
        logger.info('Clicked element with text "%s"', normalized)
        return

    raise RuntimeError(
        f'No clickable element found with text "{text}". '
        "Call getPageState or scrollDown to find it."
    )


async def click_element(selector: str) -> None:
    generic = {"a", "button", "input", "div", "span", "textarea", "select"}
    normalized = normalize_selector(selector)
    if normalized.lower() in generic:
        raise RuntimeError(
            f'Selector "{selector}" is too generic. '
            "Use getPageState to find a specific selector with id, name, or unique text."
        )
    locator = await resolve_locator(selector, single=True)
    await locator.scroll_into_view_if_needed()
    await locator.click()
    logger.info('Clicked "%s"', selector)


async def double_click(selector: str) -> None:
    locator = await resolve_locator(selector, single=True)
    await locator.scroll_into_view_if_needed()
    await locator.dblclick()
    logger.info('Double-clicked "%s"', selector)


async def click_on_screen(x: float, y: float) -> None:
    page = get_page()
    await page.mouse.click(x, y)
    logger.info("Clicked at (%s, %s)", x, y)


async def scroll_down(amount: int = 500) -> None:
    page = get_page()
    await page.evaluate("(amount) => window.scrollBy(0, amount)", amount)
    logger.info("Scrolled by %spx", amount)


async def wait_ms(ms: int = 1000) -> None:
    await asyncio.sleep(ms / 1000)
    logger.info("Waited %sms", ms)


async def press_key(key: str) -> None:
    page = get_page()
    await page.keyboard.press(key)
    logger.info("Pressed key: %s", key)


async def evaluate_script(expression: str, selector: str | None = None) -> Any:
    """
    Run a JS expression in the page context.

    If `selector` is given, the expression is evaluated against each matched
    element — use `el` to refer to the element (e.g. "el.innerText").
    Otherwise the expression runs at page scope.
    """
    page = get_page()
    expr = expression.strip()
    if not expr:
        raise RuntimeError("evaluate_script requires a non-empty expression.")

    if selector:
        locator = await resolve_locator(selector, single=False)
        count = await _locator_count(locator)
        if count == 0:
            raise RuntimeError(f'Selector "{selector}" matched no elements.')
        fn = f"(el) => ({expr})"
        result = await locator.evaluate_all(f"(nodes) => nodes.map({fn})")
        logger.info('Evaluated "%s" on %d element(s) for "%s"', expr[:80], count, selector)
        return result

    result = await page.evaluate(f"() => ({expr})")
    logger.info('Evaluated "%s"', expr[:80])
    return result


_EXTRACT_ELEMENTS_JS = """
(nodes) =>
  nodes
    .map((node) => {
      const rect = node.getBoundingClientRect();
      const inViewport =
        rect.top >= 0 &&
        rect.left >= 0 &&
        rect.bottom <= window.innerHeight &&
        rect.right <= window.innerWidth;

      const isNavLink = node.tagName === "A" || node.tagName === "BUTTON";
      const inNavContainer =
        node.closest(
          'aside, nav, header, footer, .sidebar, .nav, .menu, [role="navigation"], [role="banner"]'
        ) !== null;
      const isNoise = isNavLink && inNavContainer;

      let selector = "";
      if (node.id) {
        selector = `#${node.id}`;
      } else if (node.name) {
        selector = `${node.tagName.toLowerCase()}[name="${node.name}"]`;
      } else if (node.getAttribute("aria-label")) {
        selector = `aria-label:${node.getAttribute("aria-label")}`;
      } else if (node.placeholder) {
        selector = `placeholder:${node.placeholder}`;
      } else {
        selector = node.tagName.toLowerCase();
        if (node.className) {
          const classes = node.className
            .trim()
            .split(/\\s+/)
            .filter((c) => c && !c.includes(":") && !c.startsWith("radix-"));
          if (classes.length > 0) {
            selector += `.${classes.slice(0, 2).join(".")}`;
          }
        }
      }

      return {
        tag: node.tagName,
        id: node.id || undefined,
        name: node.name || undefined,
        type: node.type || undefined,
        placeholder: node.placeholder || undefined,
        text: node.textContent?.trim() || undefined,
        selector,
        visible: rect.width > 0 && rect.height > 0 && !isNoise,
        inViewport,
      };
    })
    .filter((node) => node.visible && node.inViewport)
"""


async def get_visible_interactive_elements() -> list[dict[str, Any]]:
    page = get_page()
    raw = await page.locator("input, textarea, button, a, select").evaluate_all(
        _EXTRACT_ELEMENTS_JS
    )

    streamlined: list[dict[str, Any]] = []
    for el in raw:
        res: dict[str, Any] = {"tag": el["tag"], "selector": el["selector"]}
        if el.get("id"):
            res["id"] = el["id"]
        if el.get("name"):
            res["name"] = el["name"]
        if el.get("type") and el["type"] not in ("submit", "button"):
            res["type"] = el["type"]
        if el.get("placeholder"):
            res["placeholder"] = el["placeholder"]
        if el.get("text") and len(el["text"]) < 80:
            res["text"] = el["text"]
        streamlined.append(res)
    return streamlined


_BLOCKER_KEYWORDS = (
    "captcha",
    "recaptcha",
    "hcaptcha",
    "unusual traffic",
    "not a robot",
    "verify you are human",
    "verify you're human",
    "automated queries",
    "before you continue",
    "access denied",
    "blocked",
    "cf-challenge",
    "challenge-platform",
)


async def detect_blockers() -> dict[str, Any]:
    """Detect CAPTCHAs, bot checks, and other page blockers."""
    page = get_page()
    title = await page.title()
    url = page.url
    body_snippet = await page.evaluate(
        "() => (document.body?.innerText || '').slice(0, 3000).toLowerCase()"
    )
    combined = f"{title} {url} {body_snippet}".lower()

    matched = [kw for kw in _BLOCKER_KEYWORDS if kw in combined]
    captcha_frames = await page.locator(
        'iframe[src*="recaptcha"], iframe[src*="captcha"], iframe[title*="recaptcha" i]'
    ).count()

    has_blocker = bool(matched) or captcha_frames > 0
    blocker_type = None
    if has_blocker:
        blocker_type = "captcha" if captcha_frames > 0 or any(
            k in matched for k in ("captcha", "recaptcha", "hcaptcha", "not a robot")
        ) else "access_blocked"

    message = None
    if has_blocker:
        message = (
            "A CAPTCHA or bot-check page was detected. "
            "Call waitForHuman so the user can solve it manually in the browser."
        )

    return {
        "has_blocker": has_blocker,
        "blocker_type": blocker_type,
        "indicators": matched,
        "captcha_frames": captcha_frames,
        "message": message,
    }


async def wait_for_human(seconds: int | None = None) -> str:
    """
    Pause automation and wait for the user to solve a CAPTCHA or blocker manually.
    Polls until the blocker clears or the timeout is reached.
    """
    timeout = seconds or config.captcha_wait_seconds
    page = get_page()

    path = await take_screenshot()
    print(
        f"\n{'=' * 50}\n"
        f"  CAPTCHA / blocker detected — action needed\n"
        f"  Solve it in the browser window, then wait...\n"
        f"  Screenshot: {path}\n"
        f"  Waiting up to {timeout}s\n"
        f"{'=' * 50}\n",
        flush=True,
    )

    elapsed = 0
    interval = 3
    while elapsed < timeout:
        await asyncio.sleep(interval)
        elapsed += interval
        blockers = await detect_blockers()
        if not blockers["has_blocker"]:
            logger.info("Blocker cleared after %ss", elapsed)
            return (
                f"Blocker cleared after {elapsed}s. "
                "Call getPageState and continue the task."
            )

    blockers = await detect_blockers()
    if blockers["has_blocker"]:
        return (
            f"Blocker still present after {timeout}s. "
            f"Indicators: {blockers['indicators']}. "
            "Ask the user to solve it and call waitForHuman again."
        )
    return f"Blocker cleared after {timeout}s. Call getPageState and continue."


async def get_page_state() -> dict[str, Any]:
    page = get_page()
    scroll_info = await page.evaluate(
        """() => ({
            scrollTop: window.scrollY || document.documentElement.scrollTop,
            scrollHeight: document.documentElement.scrollHeight,
            clientHeight: document.documentElement.clientHeight,
        })"""
    )
    blockers = await detect_blockers()
    return {
        "url": page.url,
        "title": await page.title(),
        "scroll": scroll_info,
        "blockers": blockers,
        "elements": await get_visible_interactive_elements(),
    }
