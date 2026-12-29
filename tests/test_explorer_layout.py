"""Run with Chromium on PATH and `uv run --with playwright python tests/test_explorer_layout.py`."""
import shutil
import unittest
from pathlib import Path

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None


@unittest.skipUnless(sync_playwright and shutil.which("chromium"), "Requires Playwright and Chromium")
class ExplorerLayoutTests(unittest.TestCase):
    def test_role_navigation_and_shared_headings(self):
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=shutil.which("chromium"))
            page = browser.new_page()
            page.goto((Path(__file__).resolve().parents[1] / "site/index.html").as_uri())
            page.evaluate("document.fonts.ready")
            for width in (390, 820, 821, 900, 1000, 1030, 1120):
                page.set_viewport_size({"width": width, "height": 800})
                for target in ("#role-inspector", "#role-studio"):
                    with self.subTest(width=width, target=target):
                        gap = page.locator(target).evaluate("""element => {
                            element.scrollIntoView({behavior: 'instant'});
                            return element.getBoundingClientRect().top -
                                document.querySelector('.top-bar').getBoundingClientRect().bottom;
                        }""")
                        self.assertGreaterEqual(gap, 0)
            page.locator("#role-examples summary").click()
            page.locator("[data-consume=agents]").click()
            self.assertEqual(page.locator(".consume-body code").text_content(),
                             page.locator("#copy-consume-btn").get_attribute("data-copy-raw"))
            for view in ("replay", "staging"):
                page.locator(f"[data-view={view}]").click()
                heading = page.locator(".matrix-heading .matrix-title")
                self.assertEqual(heading.evaluate("el => getComputedStyle(el).marginTop"), "0px")
            browser.close()


if __name__ == "__main__":
    unittest.main()
