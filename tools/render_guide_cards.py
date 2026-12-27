"""Regenerate optional share previews with Playwright. No network access required."""
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "web" / "share"

if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1200, "height": 630})
        page.goto((ROOT / "tools" / "guide_cards.html").as_uri())
        for key in page.evaluate("Object.keys(cards)"):
            title, body, area = page.evaluate("key => draw(key)", key)
            if title > 170 or body > area:
                raise ValueError(f"{key} needs shorter copy or a smaller heading")
            page.screenshot(path=OUT / f"{key}.png")
        browser.close()
