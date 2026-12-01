"""
Screenshot a page with headless Edge, after it has settled or after something happened in it.

Edge's own --screenshot flag fires as soon as the page loads: before a slider's
first photo arrives, before a streamed answer finishes, and it can't go below
about 500 px wide. So this drives Edge through its DevTools protocol instead:
open the page at a given size (phones emulated properly), optionally run some
JavaScript (open the assistant, type a question, press a button), wait for a CSS
selector or a fixed time, then take the picture, optionally of the full page.

    python tools/shot.py <url> <out.png> <width> <height>
        [--wait "<css selector>"] [--wait-ms 3000] [--js "<script after load>"]
        [--after-js "<script before the shot>"] [--full] [--timeout 120]

A development tool for checking the site; it uses the websocket-client package
that comes with Anaconda and is not needed to run the site.
"""
import argparse
import base64
import json
import os
import subprocess
import tempfile
import time
import urllib.request

import websocket

EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
PORT = 9334


def connect():
    """Return a DevTools websocket to the first page of the Edge just started."""
    for _ in range(60):
        try:
            pages = json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json"))
            target = next(p for p in pages if p.get("type") == "page")
            return websocket.create_connection(target["webSocketDebuggerUrl"], timeout=60)
        except Exception:
            time.sleep(0.5)
    raise SystemExit("Edge did not start")


class Page:
    """The few DevTools calls the screenshots need."""

    def __init__(self, ws):
        self.ws, self.counter = ws, 0

    def send(self, method, **params):
        self.counter += 1
        self.ws.send(json.dumps({"id": self.counter, "method": method, "params": params}))
        while True:
            msg = json.loads(self.ws.recv())
            if msg.get("id") == self.counter:
                return msg.get("result", {})

    def js(self, expr):
        r = self.send("Runtime.evaluate", expression=expr, awaitPromise=True, returnByValue=True)
        return r.get("result", {}).get("value")

    def wait_for(self, selector, timeout):
        end = time.time() + timeout
        while time.time() < end and not self.js(f"!!document.querySelector({json.dumps(selector)})"):
            time.sleep(0.5)

    def wait_images(self, timeout=20):
        """Wait until every <img> in view has finished loading (or failed). Lazy pictures off-screen
        never load, so only those inside the window count."""
        end = time.time() + timeout
        in_view = ("[...document.images].filter(i => { const r = i.getBoundingClientRect(); "
                   "return r.width && r.top < innerHeight && r.bottom > 0 && r.left < innerWidth && r.right > 0; })"
                   ".every(i => i.complete)")
        while time.time() < end and not self.js(in_view):
            time.sleep(0.5)


def shoot(page, out, width, full):
    params = {"format": "png"}
    if full:
        height = page.js("Math.max(document.documentElement.scrollHeight, document.body.scrollHeight)") or 900
        page.send("Emulation.setDeviceMetricsOverride", width=width, height=int(height),
                  deviceScaleFactor=1, mobile=width < 600)
        time.sleep(1.5)
        page.wait_images()
    shot = page.send("Page.captureScreenshot", **params)
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    with open(out, "wb") as fh:
        fh.write(base64.b64decode(shot["data"]))
    print(f"saved {out}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("url")
    ap.add_argument("out")
    ap.add_argument("width", type=int)
    ap.add_argument("height", type=int)
    ap.add_argument("--wait", default="")
    ap.add_argument("--wait-ms", type=int, default=0)
    ap.add_argument("--js", default="")
    ap.add_argument("--after-js", default="")
    ap.add_argument("--full", action="store_true")
    ap.add_argument("--timeout", type=float, default=120)
    a = ap.parse_args()

    profile = tempfile.mkdtemp(prefix="vnit-site-edge-")
    edge = subprocess.Popen([EDGE, "--headless=new", "--disable-gpu", "--no-first-run", "--hide-scrollbars",
                             f"--remote-debugging-port={PORT}", f"--user-data-dir={profile}",
                             f"--window-size={max(a.width, 600)},{a.height}", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        page = Page(connect())
        page.send("Emulation.setDeviceMetricsOverride", width=a.width, height=a.height,
                  deviceScaleFactor=1, mobile=a.width < 600)
        page.send("Page.enable")
        page.send("Page.navigate", url=a.url)
        time.sleep(2)
        page.wait_images()
        if a.js:
            page.js(a.js)
        if a.wait:
            page.wait_for(a.wait, a.timeout)
        if a.after_js:
            page.js(a.after_js)
            time.sleep(1)
        time.sleep(max(a.wait_ms, 800) / 1000)
        shoot(page, a.out, a.width, a.full)
        page.ws.close()
    finally:
        edge.terminate()


if __name__ == "__main__":
    main()
