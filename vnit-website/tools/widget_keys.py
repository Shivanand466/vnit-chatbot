"""
Check the assistant panel's keyboard use with real key presses, not clicks.

Minimise, maximise and close must work for someone who can't use a mouse: Tab
must reach the three header buttons, Enter and Space must press them, and Esc
must step back (maximised -> normal -> closed). This opens a page from the
chatbot server (port 8010) in headless Edge, presses keys through the DevTools
protocol and prints what state the panel is in after each one.

    python tools/widget_keys.py [page url]
"""
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import shot  # noqa: E402

URL = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8010/site/section/hostel/"


def key(page, name, code, vk):
    """Press and release one key; Enter and Space also need the character they type."""
    text = {"Enter": "\r", " ": " "}.get(name)
    down = {"type": "keyDown", "key": name, "code": code, "windowsVirtualKeyCode": vk}
    if text:
        down["text"] = text
    page.send("Input.dispatchKeyEvent", **down)
    page.send("Input.dispatchKeyEvent", type="keyUp", key=name, code=code, windowsVirtualKeyCode=vk)
    time.sleep(0.4)


def state(page):
    return page.js("""(() => { const p = document.querySelector('.va-panel'), b = document.querySelector('.va-minbar');
      return !p.hidden ? (p.classList.contains('va-max') ? 'maximised' : 'normal')
                       : (!b.hidden ? 'minimised' : 'closed'); })()""")


def focused(page):
    return page.js("(() => { const a = document.activeElement; "
                   "return a.getAttribute('aria-label') || a.className || a.tagName; })()")


def run(page):
    page.js("document.querySelector('.va-launcher').focus()")
    key(page, "Enter", "Enter", 13)
    print("Enter on the round button ->", state(page), "| focus:", focused(page))
    order = []
    page.js("document.querySelector('.va-min-button').focus()")
    for _ in range(3):
        order.append(focused(page))
        key(page, "Tab", "Tab", 9)
    print("Tab order from Minimise:", order)
    page.js("document.querySelector('.va-max-button').focus()")
    key(page, " ", "Space", 32)
    print("Space on Maximise ->", state(page), "| button label now:",
          page.js("document.querySelector('.va-max-button').getAttribute('aria-label')"),
          "| page scroll:", page.js("getComputedStyle(document.body).overflow"),
          "| panel top:", page.js("document.querySelector('.va-panel').getBoundingClientRect().top"),
          "| banner bottom:", page.js("document.querySelector('.demo-banner').getBoundingClientRect().bottom"))
    key(page, "Escape", "Escape", 27)
    print("Esc ->", state(page))
    key(page, "Escape", "Escape", 27)
    print("Esc again ->", state(page), "| focus:", focused(page))
    key(page, "Enter", "Enter", 13)
    page.js("document.querySelector('.va-min-button').focus()")
    key(page, "Enter", "Enter", 13)
    print("Enter on Minimise ->", state(page), "| focus:", focused(page))
    key(page, "Escape", "Escape", 27)
    print("Esc while minimised ->", state(page))
    key(page, " ", "Space", 32)
    print("Space on the bar ->", state(page))


def main():
    profile = tempfile.mkdtemp(prefix="vnit-keys-")
    edge = subprocess.Popen([shot.EDGE, "--headless=new", "--disable-gpu", "--no-first-run",
                             f"--remote-debugging-port={shot.PORT}", f"--user-data-dir={profile}",
                             "--window-size=1366,860", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        page = shot.Page(shot.connect())
        page.send("Emulation.setDeviceMetricsOverride", width=1366, height=860, deviceScaleFactor=1, mobile=False)
        page.send("Page.enable")
        page.send("Page.navigate", url=URL)
        time.sleep(3)
        run(page)
        page.js("document.querySelector('.va-min-button').click()")
        page.send("Page.navigate", url=URL.split("/site/")[0] + "/site/contact-us/")
        time.sleep(3)
        print("After moving to another page ->", state(page), "| stored:",
              page.js("sessionStorage.getItem('vnit-assistant-panel')"))
        page.ws.close()
    finally:
        edge.terminate()


if __name__ == "__main__":
    main()
