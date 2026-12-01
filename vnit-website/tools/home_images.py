"""
Download the images vnit.ac.in's home page shows, so our home page can use them offline.

The demo must work in an exam hall without internet and must not hotlink, so
the home page's own pictures (logo, slider photos, card photos, carousel
banners, ranking and scheme logos, two background patterns) are stored in
assets/img/home/. Only what the home page itself shows is taken: sections the
official page hides on every screen size, tracking pixels, tiny icons and
images from other sites are skipped and listed. The largest srcset size up to
1920 px wide is chosen; anything wider is resized to 1920 px (JPEG quality 82).

assets/img/home/manifest.json records, for every file, its source URL, the alt
text from the official page, its size and where it appears, so every picture
can be traced back to vnit.ac.in.

    python tools/home_images.py        (needs crawl/html/home-<date>.html.gz from fetch_home.py)
"""
import gzip
import io
import json
import re
import sys
from html import unescape
from pathlib import Path
from urllib.parse import urljoin, urlsplit, unquote

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch_home import TODAY, Polite  # noqa: E402
from crawl_site import CRAWL  # noqa: E402

HERE = Path(__file__).resolve().parent.parent
OUT = HERE / "assets" / "img" / "home"
CSS = CRAWL / "home-css"
MAX_WIDTH = 1920

# Elementor section id -> where its pictures appear on the page.
PLACES = {
    "header": "header logo", "07199f1": "slider", "b95d066": "slider (phone layout)",
    "b85379b": "news and updates", "7b9cf2d": "news and events cards", "4194fb5": "photo cards",
    "d88ad9d": "congratulations carousel", "96b4365": "ranking", "693ff03": "footer logo row",
}
HIDDEN_EVERYWHERE = {"4a9e662"}
CSS_BACKGROUNDS = {"2c71e31": "stats background", "4194fb5": "photo cards background"}


def home_html():
    path = CRAWL / "html" / f"home-{TODAY}.html.gz"
    if not path.exists():
        path = sorted((CRAWL / "html").glob("home-20*.html.gz"))[-1]
    return gzip.decompress(path.read_bytes()).decode("utf-8", "replace")


def sections(html):
    """(section id, its HTML) for the header and every top-level Elementor section."""
    body = html[html.find("<body"):]
    marks = [(m.start(), m.group(1)) for m in
             re.finditer(r'<section[^>]*elementor-top-section[^>]*data-id="([0-9a-f]+)"', body)]
    yield "header", body[:marks[0][0]]
    for (start, sid), (end, _) in zip(marks, marks[1:] + [(len(body), "")]):
        yield sid, body[start:end]


def best_src(tag):
    """The largest srcset candidate not wider than MAX_WIDTH, else src."""
    srcset = re.search(r'srcset="([^"]+)"', tag)
    if srcset:
        sizes = []
        for part in srcset.group(1).split(","):
            bits = part.strip().split()
            if len(bits) == 2 and bits[1].endswith("w"):
                sizes.append((int(bits[1][:-1]), bits[0]))
        fitting = [s for s in sizes if s[0] <= MAX_WIDTH]
        if fitting:
            return max(fitting)[1]
    src = re.search(r'\ssrc="([^"]+)"', tag)
    return src.group(1) if src else None


def found_images(html):
    """[(url, alt, place)] in page order, plus [(url, reason)] skipped."""
    found, skipped, seen = [], [], set()
    for sid, chunk in sections(html):
        if sid in HIDDEN_EVERYWHERE:
            for tag in re.findall(r"<img[^>]*>", chunk):
                skipped.append((best_src(tag), "section hidden on every screen size"))
            continue
        for tag in re.findall(r"<img[^>]*>", chunk):
            url = best_src(tag)
            if not url:
                continue
            if url.startswith("data:"):
                skipped.append((url[:40] + "...", "inline arrow icon (data URI); our slider draws its own arrows"))
                continue
            url = urljoin("https://vnit.ac.in/", unescape(url))
            if urlsplit(url).netloc.lower() not in ("vnit.ac.in", "www.vnit.ac.in"):
                skipped.append((url, "another site"))
                continue
            if url in seen:
                continue
            seen.add(url)
            alt = re.search(r'\salt="([^"]*)"', tag)
            found.append((url, unescape(alt.group(1)) if alt else "", PLACES.get(sid, sid)))
    return found, skipped


def css_backgrounds():
    found = []
    for css in CSS.glob("wp_content_uploads_elementor_css_post_*.css"):
        text = css.read_text(encoding="utf-8", errors="replace")
        for rule in re.findall(r"[^{}]+\{[^}]*\}", text):
            sid = re.search(r"elementor-element-([0-9a-f]+)", rule)
            url = re.search(r'url\("?([^")]+)"?\)', rule)
            if sid and url and sid.group(1) in CSS_BACKGROUNDS:
                found.append((url.group(1), "", CSS_BACKGROUNDS[sid.group(1)]))
    return list(dict.fromkeys(found))


def file_name(url, taken):
    name = unquote(urlsplit(url).path.rsplit("/", 1)[-1])
    stem, dot, ext = name.rpartition(".")
    n = 2
    while name in taken:
        name = f"{stem}-{n}.{ext}"
        n += 1
    taken.add(name)
    return name


def store(body, path):
    """Save the image, resized to MAX_WIDTH if wider. Returns (width, height)."""
    image = Image.open(io.BytesIO(body))
    if image.width <= MAX_WIDTH:
        path.write_bytes(body)
        return image.size
    height = round(image.height * MAX_WIDTH / image.width)
    image = image.resize((MAX_WIDTH, height), Image.LANCZOS)
    if path.suffix.lower() in (".jpg", ".jpeg"):
        image.convert("RGB").save(path, quality=82, optimize=True)
    else:
        image.save(path, optimize=True)
    return image.size


def crop_emblem(logo):
    """The round emblem from the official logo, without the name beside it.

    The official logo is one picture of the emblem plus the institute's name;
    our header shows the name as text (readable, selectable, translatable), so
    it uses only the emblem part of that same picture.
    """
    image = Image.open(OUT / logo["file"]).convert("RGBA")
    blank = lambda x: all(p[3] < 20 or min(p[:3]) > 235 for p in
                          (image.getpixel((x, y)) for y in range(image.height)))
    x = 5
    while x < image.width and blank(x):
        x += 1
    start = x
    while x < image.width and not blank(x):
        x += 1
    emblem = image.crop((max(0, start - 2), 0, x + 2, image.height))
    emblem = emblem.crop(emblem.getbbox())
    emblem.save(OUT / "vnit-emblem.png", optimize=True)
    return {"file": "vnit-emblem.png", "source_url": logo["source_url"], "alt": logo["alt"],
            "width": emblem.width, "height": emblem.height, "bytes": (OUT / "vnit-emblem.png").stat().st_size,
            "where": "header emblem (cropped from the official logo)"}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    found, skipped = found_images(home_html())
    found += css_backgrounds()
    net, taken, manifest = Polite(), set(), []
    for url, alt, place in found:
        try:
            _, _, kind, body = net.get(url)
        except Exception as exc:  # one failed picture shouldn't stop the rest
            skipped.append((url, f"download failed: {exc}"))
            continue
        name = file_name(url, taken)
        width, height = store(body, OUT / name)
        if width < 16 or height < 16:
            (OUT / name).unlink()
            skipped.append((url, "smaller than 16 px"))
            continue
        manifest.append({"file": name, "source_url": url, "alt": alt, "width": width, "height": height,
                         "bytes": (OUT / name).stat().st_size, "where": place})
        print(f"{name}  {width}x{height}  {place}")
    logo = next((m for m in manifest if m["where"] == "header logo"), None)
    if logo:
        manifest.append(crop_emblem(logo))
    (OUT / "manifest.json").write_text(json.dumps(
        {"fetched": TODAY, "images": manifest, "skipped": [{"url": u, "reason": r} for u, r in skipped]},
        ensure_ascii=False, indent=1), encoding="utf-8")
    total = sum(m["bytes"] for m in manifest)
    print(f"{len(manifest)} images, {total / 1e6:.1f} MB; {len(skipped)} skipped")


if __name__ == "__main__":
    main()
