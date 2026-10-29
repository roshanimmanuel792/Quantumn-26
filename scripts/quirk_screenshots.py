"""Screenshot the Quirk links in visualizer/quirk_links.md into figures/quirk_*.png (cropped to the circuit).

Needs Playwright with Chromium (pip install playwright; playwright install chromium) and internet access.
"""
import re
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
LINK = re.compile(r"- \[(.+?)\]\((https://algassert\.com/quirk#circuit=.+?)\)$", re.M)

if __name__ == "__main__":
    links = LINK.findall((ROOT / "visualizer" / "quirk_links.md").read_text(encoding="utf-8"))
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1600, "height": 900})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        for i, (name, url) in enumerate(links, 1):
            page.goto(url)
            page.wait_for_timeout(2500)  # Quirk draws on a canvas after load; no DOM signal to wait on
            assert not errors, (name, errors)
            wires = 9 if "3 rounds" in name else 7 if "2 rounds" in name else 5
            # shortcut: crop box matches Quirk 2.3's default layout (circuit starts at y=190, 50 px per wire)
            out = ROOT / "figures" / f"quirk_{i}.png"
            page.screenshot(path=str(out), clip={"x": 0, "y": 190, "width": 1600, "height": 50 * wires + 55})
            print("wrote", out, "|", name)
        browser.close()
