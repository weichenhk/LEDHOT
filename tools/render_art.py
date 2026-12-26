"""Optional asset rebuild. Requires Playwright and a local Chromium browser."""
import base64
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent

with sync_playwright() as helper:
    browser = helper.chromium.launch()
    page = browser.new_page()
    page.add_script_tag(path=ROOT / "tools" / "panels.js")
    for i, name in enumerate(["matrix.webp", "matrix-2.webp", "matrix-3.webp", "social.png"]):
        url = page.evaluate("i => panel(i % 3, i === 3)", i)
        (ROOT / "web" / name).write_bytes(base64.b64decode(url.split(",")[1]))
    browser.close()
