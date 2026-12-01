"""
Take the home page's content out of the fresh copy of vnit.ac.in's home page.

Our home page is rebuilt to look like the official one, section by section, and
every word on it must be traceable to what vnit.ac.in sent (check_faithful.py).
So nothing is typed by hand: this reads crawl/html/home-<date>.html.gz (saved by
fetch_home.py) and writes content/home.json with the text, links and pictures of
each section in the official order. build_site.py turns that into the page.

Lists that the official page repeats so they can scroll in a loop (the events)
are kept once. Pictures are referred to by their file in assets/img/home/, found
through the manifest written by home_images.py, so a picture that wasn't
downloaded can't slip in as a link to vnit.ac.in.

    python tools/home_content.py
"""
import json
import re
import sys
from html import unescape
from pathlib import Path
from urllib.parse import urljoin

sys.path.insert(0, str(Path(__file__).resolve().parent))
from home_images import OUT as IMAGES, home_html, sections  # noqa: E402

HERE = Path(__file__).resolve().parent.parent
CONTENT = HERE / "content" / "home.json"


def text(fragment):
    """Visible text of an HTML fragment, whitespace collapsed (characters kept exactly)."""
    fragment = re.sub(r"<(script|style)[\s\S]*?</\1>", " ", fragment)
    fragment = re.sub(r"<[^>]+>", " ", fragment)
    return re.sub(r"[\s\xa0]+", " ", unescape(fragment)).strip()


def full_url(href):
    return urljoin("https://vnit.ac.in/", unescape(href.strip()))


def links(fragment):
    """[{label, href}] for every <a href> with text, in order."""
    out = []
    for href, inner in re.findall(r'<a\s[^>]*?href="([^"]+)"[^>]*>([\s\S]*?)</a>', fragment):
        label = text(inner)
        if label:
            out.append({"label": label, "href": full_url(href)})
    return out


class Pictures:
    """Maps an official image URL to our downloaded file (via the manifest)."""

    def __init__(self):
        manifest = json.loads((IMAGES / "manifest.json").read_text(encoding="utf-8"))
        self.by_name = {}
        for item in manifest["images"]:
            self.by_name[self.key(item["source_url"])] = item

    @staticmethod
    def key(url):
        """The file name without WordPress's size suffix, so any srcset size finds the file."""
        name = url.split("?")[0].rsplit("/", 1)[-1]
        return re.sub(r"-\d+x\d+(?=\.\w+$)", "", name).replace("-scaled", "")

    def find(self, url):
        item = self.by_name.get(self.key(url))
        return item and {"file": item["file"], "alt": item["alt"], "width": item["width"], "height": item["height"]}

    def all_in(self, fragment):
        found = []
        for tag in re.findall(r"<img[^>]*>", fragment):
            src = re.search(r'\ssrc="([^"]+)"', tag)
            picture = src and self.find(full_url(src.group(1)))
            if picture and picture not in found:
                found.append(picture)
        return found


def ticker(chunk):
    inner = re.search(r"<marquee[\s\S]*?</marquee>", chunk).group(0)
    first = text(inner.split("<a", 1)[0])
    return [{"label": first, "href": ""}] + links(inner)


def side_lists(chunk):
    """The two navy link lists either side of the slider."""
    lists = re.findall(r'<ul class="elementor-icon-list-items">([\s\S]*?)</ul>', chunk)
    return links(lists[0]), links(lists[-1])


def slides(chunk, pictures):
    """Each slide's picture and the caption shown under it (the hidden slide titles are left out)."""
    backgrounds = re.findall(r'<div class="n2-ss-slide-background" data-public-id="\d+"[\s\S]*?<img[^>]*src="([^"]+)"', chunk)
    bodies = re.split(r'<div[^>]*class="n2-ss-slide [^"]*"', chunk)[1:]
    out = []
    for src, body in zip(backgrounds, bodies):
        layers = re.findall(r'<div[^>]*class="[^"]*n2-ss-item-content[^"]*"[^>]*>([\s\S]*?)</div>', body)
        caption = " ".join(t for t in (text(x) for x in layers) if t)
        picture = pictures.find(full_url(src))
        if picture:
            out.append({**picture, "caption": caption})
    return out


def news_updates(chunk):
    items = []
    for para in re.findall(r"<p[^>]*>([\s\S]*?)</p>", chunk):
        found = links(para)
        if found:
            items.append({**found[0], "new": "new.png" in para})
    return {"title": text(re.search(r"<h2[^>]*>([\s\S]*?)</h2>", chunk).group(1)), "items": items}


def icon_boxes(chunk):
    boxes = []
    for icon, title in re.findall(r'<i aria-hidden="true" class="([^"]+)"></i>[\s\S]*?<h3[^>]*>([\s\S]*?)</h3>', chunk):
        found = links(title)
        if found:
            boxes.append({**found[0], "icon": icon.split()[-1].replace("fa-", "")})
    return boxes


def card_list(fragment):
    items, seen = [], set()
    for li in re.findall(r"<li[^>]*>([\s\S]*?)</li>", fragment):
        found = links(li)
        if not found or found[0]["label"] in seen:
            continue
        seen.add(found[0]["label"])
        label, _, date = found[0]["label"].partition("📅")
        items.append({"label": label.strip(), "date": date.strip(), "href": found[0]["href"]})
    return items


def three_cards(chunk, pictures):
    news_at, events_at = chunk.find("Latest VNIT News"), chunk.find("Upcoming VNIT Events")
    all_news, all_events = chunk.find("All News"), chunk.find("All Events")
    news_part, events_part, social_part = chunk[:all_news + 400], chunk[all_news + 400:all_events + 400], chunk[all_events + 400:]
    head = lambda part, at: text(chunk[chunk.rfind(">", 0, at) + 1:chunk.find("<", at)])
    videos = re.findall(r'<iframe[^>]*src="https://www\.youtube\.com/embed/([\w-]+)', social_part)
    return {
        "news": {"picture": pictures.all_in(news_part)[0], "title": head(news_part, news_at),
                 "items": card_list(chunk[news_at:all_news]), "more": links(chunk[all_news - 300:all_news + 50])[-1]},
        "events": {"picture": pictures.all_in(events_part)[0], "title": head(events_part, events_at),
                   "items": card_list(chunk[events_at:all_events]),
                   "more": links(chunk[all_events - 300:all_events + 50])[-1]},
        "social": {"title": text(re.search(r"<h2[^>]*>([\s\S]*?)</h2>", social_part).group(1)),
                   "videos": [f"https://www.youtube.com/watch?v={v}" for v in videos],
                   "links": links(social_part)},
    }


def photo_cards(chunk, pictures):
    cards = []
    parts = re.split(r'(?=<div class="elementor-image-box-wrapper")', chunk)[1:]
    for part in parts:
        title = re.search(r"<h3[^>]*>([\s\S]*?)</h3>", part)
        para = re.search(r'<p class="elementor-image-box-description">([\s\S]*?)</p>', part)
        # The official Recruitment heading wraps a mistyped link around the right one: take the innermost.
        hrefs = re.findall(r'href="([^"]+)"', title.group(1)) if title else []
        cards.append({"picture": pictures.all_in(part)[0], "title": text(title.group(1)),
                      "href": full_url(hrefs[-1]) if hrefs else "",
                      "items": [{**link, "number": number} for number, link in zip(
                          re.findall(r"(\d\))\s*<a", para.group(1)), links(para.group(1)))]})
    return cards


def counters(chunk):
    return {"title": text(re.search(r"<h2[^>]*>([\s\S]*?)</h2>", chunk).group(1)),
            "items": [{"label": text(label), "number": number} for label, number in re.findall(
                r'elementor-counter-title">([\s\S]*?)</div>[\s\S]*?data-to-value="(\d+)"', chunk)]}


def rankings(chunk, pictures):
    titles = [text(t) for t in re.findall(r"<h2[^>]*>([\s\S]*?)</h2>", chunk)]
    return {"title": titles[0], "items": [{"title": t, "picture": p} for t, p in zip(titles[1:], pictures.all_in(chunk))]}


def pieces(fragment):
    """A paragraph as [{text}] and [{label, href}] pieces in order, so it renders exactly as written
    (the official "ICT Initiatives" line is two links, "I" and "CT Initiatives…")."""
    out = []
    for part in re.split(r'(<a\s[^>]*?href="[^"]+"[^>]*>[\s\S]*?</a>)', fragment):
        link = links(part) if part.startswith("<a") else []
        if link:
            out.append(link[0])
        elif text(part):
            out.append({"text": re.sub(r"[\s\xa0]+", " ", unescape(re.sub(r"<[^>]+>", "", part)))})
    return out


def footer(chunk, copyright_chunk, pictures):
    headings = [text(h) for h in re.findall(r"<h1[^>]*>([\s\S]*?)</h1>", chunk)]
    lists = re.split(r"<h1[^>]*>[\s\S]*?</h1>", chunk)[1:]
    important = [pieces(p) for p in re.findall(r"<p[^>]*>([\s\S]*?)</p>", lists[0])]
    return {"headings": headings, "important": [row for row in important if row], "quick": links(lists[1]),
            "logos": pictures.all_in(lists[2]), "copyright": text(copyright_chunk)}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    pictures = Pictures()
    parts = dict(sections(home_html()))
    left, right = side_lists(parts["07199f1"])
    home = {
        "ticker": ticker(parts["297db00"]),
        "left_links": left, "right_links": right,
        "slides": slides(parts["07199f1"], pictures),
        "news_updates": news_updates(parts["b85379b"]),
        "icon_boxes": icon_boxes(parts["3e50c57"]),
        "cards": three_cards(parts["7b9cf2d"], pictures),
        "photo_cards": photo_cards(parts["4194fb5"], pictures),
        "carousel": pictures.all_in(parts["d88ad9d"]),
        "stats": counters(parts["2c71e31"]),
        "ranking": rankings(parts["96b4365"], pictures),
        "footer": footer(parts["693ff03"], parts["5ce537a"], pictures),
        "backgrounds": {item["where"]: item["file"] for item in
                        json.loads((IMAGES / "manifest.json").read_text(encoding="utf-8"))["images"]
                        if "background" in item["where"]},
    }
    CONTENT.write_text(json.dumps(home, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"content/home.json: {len(home['slides'])} slides, {len(home['news_updates']['items'])} updates, "
          f"{len(home['cards']['news']['items'])} news, {len(home['cards']['events']['items'])} events, "
          f"{len(home['photo_cards'])} photo cards, {len(home['carousel'])} carousel pictures")


if __name__ == "__main__":
    main()
