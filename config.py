"""Application configuration loaded from environment variables."""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

PROJECT_ROOT = Path(__file__).resolve().parent

# Prefer project-local Playwright browsers when present (see README setup).
_local_browsers = PROJECT_ROOT / ".playwright-browsers"
if _local_browsers.exists():
    os.environ["PLAYWRIGHT_BROWSERS_PATH"] = str(_local_browsers)


def _env_bool(key: str, default: bool = False) -> bool:
    value = os.getenv(key, str(default)).lower()
    return value in {"1", "true", "yes", "on"}


def _env_int(key: str, default: int) -> int:
    return int(os.getenv(key, str(default)))


@dataclass(frozen=True)
class Config:
    headless: bool = _env_bool("HEADLESS", False)
    browser_type: str = os.getenv("BROWSER_TYPE", "chromium")
    default_timeout: int = _env_int("DEFAULT_TIMEOUT", 30000)
    slow_mo: int = _env_int("SLOW_MO", 0)
    target_url: str = os.getenv(
        "TARGET_URL", "https://ui.shadcn.com/docs/forms/react-hook-form"
    )
    form_name_value: str = os.getenv("FORM_NAME_VALUE", "Automation Agent Demo")
    form_description_value: str = os.getenv(
        "FORM_DESCRIPTION_VALUE",
        "This form was filled automatically by the website automation agent "
        "using Playwright. It demonstrates intelligent element detection and "
        "autonomous form filling.",
    )
    log_level: str = os.getenv("LOG_LEVEL", "INFO")
    screenshot_dir: Path = PROJECT_ROOT / os.getenv("SCREENSHOT_DIR", "screenshots")
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    openai_model: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    google_api_key: str = os.getenv("GOOGLE_API_KEY", "")
    nvidia_api_key: str = os.getenv("NVIDIA_API_KEY", "")
    nvidia_model: str = os.getenv(
        "NVIDIA_MODEL", "meta/llama-3.1-8b-instruct"
    )
    nvidia_base_url: str = os.getenv(
        "NVIDIA_BASE_URL", "https://integrate.api.nvidia.com/v1"
    )
    nvidia_temperature: float = float(os.getenv("NVIDIA_TEMPERATURE", "0.2"))
    nvidia_top_p: float = float(os.getenv("NVIDIA_TOP_P", "0.7"))
    nvidia_max_tokens: int = _env_int("NVIDIA_MAX_TOKENS", 512)
    skip_query_enhancement: bool = _env_bool("SKIP_QUERY_ENHANCEMENT", True)
    captcha_wait_seconds: int = _env_int("CAPTCHA_WAIT_SECONDS", 120)


config = Config()
