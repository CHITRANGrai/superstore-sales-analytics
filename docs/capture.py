"""Capture the three dashboard pages with Playwright."""

from pathlib import Path

from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parent / "screenshots"
BASE = "http://127.0.0.1:8765"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.goto(BASE, wait_until="networkidle")
        page.wait_for_selector("#kpis article")
        before = page.locator("#kpis article strong").first.inner_text()
        page.screenshot(path=str(OUT / "executive.png"), full_page=True)
        page.locator("#filters label", has_text="West").locator("input").check()
        page.wait_for_timeout(400)
        after = page.locator("#kpis article strong").first.inner_text()
        (OUT / "filter-check.txt").write_text(f"before {before}\nafter {after}\n", encoding="utf-8")
        if before == after:
            raise SystemExit(f"filter did not change the sales card: {before}")
        page.evaluate("() => toggleCross('c', 'Furniture')")
        page.wait_for_timeout(300)
        chip = page.locator("#cross").inner_text()
        (OUT / "filter-check.txt").write_text(
            f"before {before}\nafter {after}\nchip {chip}\n",
            encoding="utf-8",
        )
        page.evaluate("() => { state.cross = null; state.category.clear(); state.region.clear(); render(); }")
        page.goto(BASE + "/drill.html", wait_until="networkidle")
        page.wait_for_selector("#kpis article")
        page.screenshot(path=str(OUT / "drill.png"), full_page=True)
        page.goto(BASE + "/details.html", wait_until="networkidle")
        page.wait_for_selector("#table-body tr")
        page.screenshot(path=str(OUT / "details.png"), full_page=True)
        browser.close()
    print((OUT / "filter-check.txt").read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
