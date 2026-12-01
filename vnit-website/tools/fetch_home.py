"""
Fetch a fresh copy of vnit.ac.in's home page and the stylesheets it links to.

Our home page is rebuilt to look like the official one, so it needs the
official HTML (for the sections, their text and the images they show) and its
CSS (for colours, sizes and fonts). The text on our home page must be traceable
to what vnit.ac.in sent, so the HTML is saved into the crawl as
crawl/html/home-<date>.html.gz and added to crawl/manifest.json under its own
key (a "#home-<date>" fragment, which the crawler never produces, so the
crawl's own entry for the home page is left alone). The stylesheets are only
for studying the layout and go to crawl/home-css/ (not committed).

Polite like tools/crawl_site.py: robots.txt, its user agent, one request a second.

    python tools/fetch_home.py
"""
import gzip
import json
import re
import sys
import time
import urllib.robotparser
from datetime import date
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
from crawl_site import CRAWL, HTML_DIR, MANIFEST, SITE, get  # noqa: E402

CSS_DIR = CRAWL / "home-css"
TODAY = date.today().isoformat()
HOME_KEY = f"{SITE}/#home-{TODAY}"


class Stylesheets(HTMLParser):
    """The href of every <link rel="stylesheet">."""

    def __init__(self):
        super().__init__()
        self.hrefs = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "link" and "stylesheet" in (a.get("rel") or "") and a.get("href"):
            self.hrefs.append(a["href"])


class Polite:
    """One request a second, only what robots.txt allows, only vnit.ac.in."""

    def __init__(self):
        self.robots = urllib.robotparser.RobotFileParser(SITE + "/robots.txt")
        self.robots.read()
        self.last = 0.0

    def get(self, url):
        if urlsplit(url).netloc.lower() not in ("vnit.ac.in", "www.vnit.ac.in"):
            raise ValueError(f"not vnit.ac.in: {url}")
        if not self.robots.can_fetch("*", url):
            raise PermissionError(f"robots.txt disallows {url}")
        wait = 1.0 - (time.time() - self.last)
        if wait > 0:
            time.sleep(wait)
        self.last = time.time()
        return get(url)


def save_home(html_bytes, final_url, status):
    name = f"home-{TODAY}.html.gz"
    (HTML_DIR / name).write_bytes(gzip.compress(html_bytes))
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    manifest[HOME_KEY] = {"fetched": TODAY, "file": name, "final_url": final_url, "status": status}
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    return name


def save_css(net, html_text, base):
    parser = Stylesheets()
    parser.feed(html_text)
    CSS_DIR.mkdir(parents=True, exist_ok=True)
    saved = []
    for href in parser.hrefs:
        url = urljoin(base, href)
        if urlsplit(url).netloc.lower() not in ("vnit.ac.in", "www.vnit.ac.in"):
            print(f"  skipped (other site): {url}")
            continue
        try:
            _, _, _, body = net.get(url)
        except Exception as exc:  # one missing stylesheet shouldn't stop the rest
            print(f"  failed: {url} ({exc})")
            continue
        name = re.sub(r"[^a-zA-Z0-9.]+", "_", urlsplit(url).path.strip("/"))[-120:]
        (CSS_DIR / name).write_bytes(body)
        saved.append((url, name, len(body)))
    (CSS_DIR / "index.json").write_text(json.dumps(saved, indent=1), encoding="utf-8")
    return saved


def main():
    net = Polite()
    status, final_url, _, body = net.get(SITE + "/")
    name = save_home(body, final_url, status)
    print(f"home page: {len(body):,} bytes -> crawl/html/{name} (manifest key {HOME_KEY})")
    saved = save_css(net, body.decode("utf-8", "replace"), final_url)
    print(f"{len(saved)} stylesheets -> {CSS_DIR.relative_to(CRAWL.parent)}")


if __name__ == "__main__":
    main()
