"""Assignment demo — scripted shadcn form fill (for viva)."""

from __future__ import annotations

import logging

from config import config
from tools import browser_tools as browser

logger = logging.getLogger("automation-agent.assignment")


async def run_assignment() -> None:
    """Run the college assignment task: fill shadcn React Hook Form demo."""
    logger.info("Running assignment demo task...")
    await browser.open_browser()
    try:
        await browser.navigate_to_url(config.target_url)
        await browser.take_screenshot()

        page = browser.get_page()
        form = page.locator("#form-rhf-demo, form").first
        if await form.count() > 0:
            await form.scroll_into_view_if_needed()

        await browser.fill_input("#form-rhf-demo-title", config.form_name_value)
        await browser.fill_input("#form-rhf-demo-description", config.form_description_value)
        await browser.take_screenshot()

        title_val = await page.locator("#form-rhf-demo-title").input_value()
        desc_val = await page.locator("#form-rhf-demo-description").input_value()
        logger.info("Name field: %s", title_val)
        logger.info("Description field: %s", desc_val[:80])

        if not config.headless:
            await page.wait_for_timeout(5000)
    finally:
        await browser.close_browser()
