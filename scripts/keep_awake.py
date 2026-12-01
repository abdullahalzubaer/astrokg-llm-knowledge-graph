"""Keep the live demo awake: open it in a headless browser, as a visitor would.

Streamlit Community Cloud puts an app to sleep after 12 hours without visitors. A plain HTTP request only loads
the page shell, so this script opens the app in a real (headless) browser. If the app is already asleep, it clicks
the wake-up button (fallback). It tries up to ATTEMPTS times, WAIT seconds apart, and stops at the first success.
Run by .github/workflows/keep-awake.yml every 6 hours; needs no keys.

    python scripts/keep_awake.py [--attempts 3] [--wait 300]
"""
import argparse
import sys
import time

from playwright.sync_api import sync_playwright

URL = "https://astrokg.streamlit.app/"
APP_MARKER = "Tech stack"                          # text only the running app shows (sidebar page link)
WAKE_BUTTON = "Yes, get this app back up"           # Streamlit's button on the sleep page


def visit(timeout: int = 180) -> bool:
    """Open the app once; True when the app itself is on screen."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.goto(URL, wait_until="domcontentloaded", timeout=60_000)
        clicked = False
        end = time.time() + timeout
        while time.time() < end:
            for frame in page.frames:                # the app runs inside an iframe of the page
                try:
                    if frame.get_by_text(APP_MARKER).count():
                        print("app is up" + (" (woken from sleep)" if clicked else ""))
                        page.wait_for_timeout(20_000)    # stay a moment, like a visitor
                        browser.close()
                        return True
                    wake = frame.get_by_role("button", name=WAKE_BUTTON)
                    if not clicked and wake.count():
                        print("app is asleep: clicking the wake-up button")
                        wake.first.click()
                        clicked = True
                except Exception:                    # frame reloaded while we looked; look again
                    pass
            page.wait_for_timeout(3_000)
        browser.close()
        return False


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--attempts", type=int, default=3)
    ap.add_argument("--wait", type=int, default=300, help="seconds between attempts")
    args = ap.parse_args()
    for i in range(1, args.attempts + 1):
        print(f"attempt {i}/{args.attempts}: opening {URL}")
        try:
            if visit():
                return 0
            print("the app did not appear in time")
        except Exception as e:
            print(f"failed: {e}")
        if i < args.attempts:
            time.sleep(args.wait)
    return 1                                         # all attempts failed: the run turns red and GitHub emails


if __name__ == "__main__":
    sys.exit(main())
