"""Builds the VNIT website (a student project demo): every crawled page of vnit.ac.in.

Reads what tools/extract.py made from the full crawl of vnit.ac.in
(content/site.json, content/menus.json, content/pages/*.html), the home page's
content and pictures from a fresh copy of vnit.ac.in's home page
(content/home.json and assets/img/home/, from tools/home_content.py and
tools/home_images.py), and the notice list (content/notices.json, from
tools/notices.py), and writes dist/: one page per vnit.ac.in page, at the
same path (vnit.ac.in/engineering/cse/ becomes dist/engineering/cse/index.html),
with the real site's menus, a news archive, the notice list and the home page.
Every link inside the site is relative, so dist/ works from the folder, from any
web server, and under /site/ on the chatbot server.

Standard library only, so it runs on the exam-hall laptop with no installs.
"""
import html
import json
import re
import shutil
import sys
from pathlib import Path
from string import Template
from urllib.parse import unquote

HERE = Path(__file__).resolve().parent
CONTENT = HERE / "content"
TEMPLATES = HERE / "templates"
DIST = HERE / "dist"

HINDI_NAME = "विश्वेश्वरय्या राष्ट्रीय प्रौद्योगिकी संस्थान, नागपुर, भारत"
NEWS_ARCHIVE = "/news-archive/"
NOTICES = "/notices/"

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
PHONE = re.compile(r"(?<![\w/.-])(?:\+91[- ]?)?(?:\(?0\d{2,4}\)?[- ]?\d{3}[- ]?\d{1,4}[- ]?\d{0,4}|[6-9]\d{9})(?![\w/-])")


# ---------------------------------------------------------------- small helpers

def esc(text):
    return html.escape(text, quote=True)


def tidy(line):
    return re.sub(r"\s+", " ", line.replace("\xa0", " ")).strip()


def load_json(name):
    return json.loads((CONTENT / name).read_text(encoding="utf-8"))


def linkify(text):
    """Escapes text, turning emails and phone numbers into mailto:/tel: links."""
    parts, pos = [], 0
    matches = sorted(list(EMAIL.finditer(text)) + list(PHONE.finditer(text)), key=lambda m: m.start())
    for m in matches:
        if m.start() < pos:
            continue
        parts.append(esc(text[pos:m.start()]))
        value = m.group(0)
        digits = re.sub(r"[^\d+]", "", value)
        if "@" in value:
            parts.append(f'<a href="mailto:{esc(value)}">{esc(value)}</a>')
        elif len(digits.lstrip("+")) >= 10:
            parts.append(f'<a href="tel:{digits}">{esc(value)}</a>')
        else:
            parts.append(esc(value))
        pos = m.end()
    parts.append(esc(text[pos:]))
    return "".join(parts)


def join_pieces(bits):
    """Text and links of one footer line; two links side by side get a space, as on vnit.ac.in."""
    out = ""
    for bit in bits:
        if out.endswith("</a>") and bit.startswith("<a"):
            out += " "
        out += bit
    return out


# Small icons drawn here, in place of the Font Awesome web font vnit.ac.in loads (no web fonts offline).
ICONS = {
    "facebook": '<path d="M14 8h3V4h-3c-2.8 0-4.5 1.8-4.5 4.6V11H7v4h2.5v7h4v-7H17l.6-4h-4.1V9c0-.6.3-1 .9-1z"/>',
    "x": '<path d="M4 4h4.5l4 5.6L17.2 4H20l-6.2 7.3L21 20h-4.5l-4.4-6-5.1 6H4.2l6.6-7.6z"/>',
    "youtube": ('<path d="M2.5 8.2c.2-1.7 1-2.6 2.6-2.8C7.3 5.1 9.7 5 12 5s4.7.1 6.9.4c1.6.2 2.4 1.1 2.6 2.8'
                '.2 1.3.3 2.5.3 3.8s-.1 2.5-.3 3.8c-.2 1.7-1 2.6-2.6 2.8-2.2.3-4.6.4-6.9.4s-4.7-.1-6.9-.4'
                'c-1.6-.2-2.4-1.1-2.6-2.8-.2-1.3-.3-2.5-.3-3.8s.1-2.5.3-3.8zM10 9v6l5.2-3z"/>'),
    "instagram": ('<path d="M7.5 3h9A4.5 4.5 0 0121 7.5v9a4.5 4.5 0 01-4.5 4.5h-9A4.5 4.5 0 013 16.5v-9'
                  'A4.5 4.5 0 017.5 3zm0 2A2.5 2.5 0 005 7.5v9A2.5 2.5 0 007.5 19h9a2.5 2.5 0 002.5-2.5v-9'
                  'A2.5 2.5 0 0016.5 5zM12 8a4 4 0 110 8 4 4 0 010-8zm0 2a2 2 0 100 4 2 2 0 000-4z'
                  'm4.6-4.1a1.1 1.1 0 110 2.2 1.1 1.1 0 010-2.2z"/>'),
    "linkedin": ('<path d="M5 9h3.2v11H5zM6.6 3.5a1.9 1.9 0 110 3.8 1.9 1.9 0 010-3.8zM10.2 9h3.1v1.5'
                 'c.5-.9 1.7-1.8 3.4-1.8 3.3 0 3.9 2.2 3.9 5V20h-3.2v-5.6c0-1.4 0-3.1-1.9-3.1s-2.2 1.5-2.2 3'
                 'V20h-3.1z"/>'),
    "graduation-cap": ('<path d="M12 4L1 9l11 5 8.5-3.9V16h2V9zM5.5 13.3v3.5c0 1.6 2.9 3.2 6.5 3.2'
                       's6.5-1.6 6.5-3.2v-3.5L12 16.3z"/>'),
    "file-alt": '<path d="M6 2h8.5L20 7.5V22H6zm8 1.5V8h4.5zM8.5 11v1.6h9V11zm0 3.4V16h9v-1.6zm0 3.4v1.6h6v-1.6z"/>',
    "user-edit": ('<path d="M9 4a4 4 0 110 8 4 4 0 010-8zM2 20c0-3.3 3.1-6 7-6 1.3 0 2.5.3 3.5.8L10 20z'
                  'm11.6.4l.6-3 5.3-5.3 2.4 2.4-5.3 5.3z"/>'),
    "receipt": ('<path d="M5 2l1.75 1.5L8.5 2l1.75 1.5L12 2l1.75 1.5L15.5 2l1.75 1.5L19 2v20l-1.75-1.5'
                'L15.5 22l-1.75-1.5L12 22l-1.75-1.5L8.5 22l-1.75-1.5L5 22zm3 5.5V9h8V7.5zm0 4V13h8v-1.5z'
                'm0 4V17h5v-1.5z"/>'),
    "calendar-alt": ('<path d="M7 2h2v2h6V2h2v2h3v18H4V4h3zM6 9v11h12V9zm2 2h2v2H8zm3 0h2v2h-2zm3 0h2v2h-2z'
                     'm-6 3h2v2H8zm3 0h2v2h-2zm3 0h2v2h-2z"/>'),
    "play": '<path d="M8 5v14l11-7z"/>',
}


def icon(name):
    return f'<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">{ICONS.get(name, "")}</svg>'


def external(url, text, css=""):
    cls = f' class="{css}"' if css else ""
    return f'<a{cls} href="{esc(url)}" target="_blank" rel="noopener">{esc(text)}</a>'


def out_file(path):
    """dist/ file for a site path: /a/b/ -> a/b/index.html, / -> index.html, /404.html -> 404.html."""
    inner = path.strip("/")
    if inner.endswith(".html"):
        return inner
    return f"{inner}/index.html" if inner else "index.html"


def norm_url(url):
    url = re.sub(r"^http://", "https://", url.split("#")[0].split("?")[0])
    url = url.replace("://www.", "://").replace("/index.php/", "/")
    if not url.endswith("/") and "." not in url.rsplit("/", 1)[-1]:
        url += "/"
    return url


# ---------------------------------------------------------------- the site

class Site:
    """Everything the page builders share: pages, menus, links, the page frame."""

    def __init__(self):
        self.pages = load_json("site.json")
        self.menus = load_json("menus.json")
        self.notices = load_json("notices.json")
        self.home = load_json("home.json")
        self.by_path = {p["path"]: p for p in self.pages}
        self.subsite_titles = {s: self.by_path[s]["title"] for s in self.menus if s in self.by_path}
        self.base = Template((TEMPLATES / "base.html").read_text(encoding="utf-8"))
        self.built = []
        self.footer_cache = None

    def href(self, target, root):
        """(href on our site, opens elsewhere?) for a target from content or menus."""
        if target.startswith("vnit:"):
            path = target[len("vnit:"):]
            if re.match(r"/(index\.php/)?category/", path):
                return root + out_file(NEWS_ARCHIVE), False
            if path in self.by_path or path == "/":
                return root + out_file(path), False
            return "https://vnit.ac.in" + path, True
        if target.startswith(("http://", "https://")):
            n = norm_url(target)
            if n.startswith("https://vnit.ac.in/") and "/wp-content/" not in n:
                return self.href("vnit:" + n[len("https://vnit.ac.in"):], root)
            return target, True
        return target, False

    def link(self, target, text, root):
        if not target:
            return f'<span class="menu-label">{esc(text)}</span>'
        href, outside = self.href(target, root)
        extra = ' target="_blank" rel="noopener"' if outside else ""
        return f'<a href="{esc(href)}"{extra}>{esc(text)}</a>'

    def home_href(self, url, root):
        """Like href, for links taken from the official home page. A vnit.ac.in address with a query
        (?page_id=…) can't be matched to a copied page, so it opens on vnit.ac.in; an #anchor is kept."""
        if not url:
            return "", False
        if "?" in url and "vnit.ac.in" in url.split("?")[0]:
            return url, True
        href, outside = self.href(url, root)
        anchor = url.partition("#")[2]
        if anchor and not outside:
            href += "#" + anchor
        return href, outside

    def home_link(self, url, text, root, css=""):
        href, outside = self.home_href(url, root)
        cls = f' class="{css}"' if css else ""
        extra = ' target="_blank" rel="noopener"' if outside else ""
        return f'<a{cls} href="{esc(href)}"{extra}>{esc(text)}</a>'

    # ------------------------------------------------ menus

    def menu_items(self, items, root):
        out = []
        for item in items:
            label = self.link(item["href"], item["label"], root)
            if item["children"]:
                out.append(f'<li class="has-children">{label}<ul>{self.menu_items(item["children"], root)}</ul></li>')
            else:
                out.append(f"<li>{label}</li>")
        return "".join(out)

    def main_menu(self, root, section):
        current = ' aria-current="page"' if section == "home" else ""
        items = [f'      <li><a href="{root}index.html"{current}>Home</a></li>']
        for item in self.menus.get("/", []):
            if item["label"] == "Home":
                continue
            if item["children"]:
                top = f"<li>{self.link(item['href'], item['label'], root)}</li>" if item["href"] else ""
                items.append(
                    f'      <li><button class="menu-button" type="button" aria-expanded="false">{esc(item["label"])}</button>'
                    f'<ul class="submenu">{top}{self.menu_items(item["children"], root)}</ul></li>')
            else:
                items.append(f'      <li>{self.link(item["href"], item["label"], root)}</li>')
        items.append(f'      <li><a href="{root}{out_file(NEWS_ARCHIVE)}">News</a></li>')
        items.append(f'      <li><a href="{root}{out_file(NOTICES)}">Notices</a></li>')
        return "\n".join(items)

    def side_menu(self, page, root):
        """A sub-site's own menu (department, section) beside its pages."""
        sub = page.get("subsite", "/")
        if sub == "/" or not self.menus.get(sub):
            return ""
        title = self.subsite_titles.get(sub, "")
        home = f'<a href="{root}{out_file(sub)}">{esc(title)}</a>' if title else ""
        return (f'  <aside class="side-menu" aria-label="{esc(title or "Section")} menu">\n'
                f'    <h2 class="side-menu-title">{home}</h2>\n'
                f'    <ul>{self.menu_items(self.menus[sub], root)}</ul>\n  </aside>\n')

    # ------------------------------------------------ frame (header, ticker and footer as on vnit.ac.in)

    def social(self):
        """The square social icons at the right of the header, to VNIT's own accounts."""
        out = []
        order = ["Facebook", "Twitter", "Youtube", "Instagram", "Linkedin"]  # the official header's order
        links = sorted(self.home["cards"]["social"]["links"],
                       key=lambda i: order.index(i["label"].replace("Find Us on", "").strip()))
        for item in links:
            name = item["label"].replace("Find Us on", "").strip()
            key = {"Twitter": "x"}.get(name, name.lower())
            out.append(f'      <a class="social social-{key}" href="{esc(item["href"])}" target="_blank" rel="noopener" '
                       f'title="VNIT on {esc(name)}" aria-label="VNIT on {esc(name)}">{icon(key)}</a>')
        return "\n".join(out)

    def ticker(self, root):
        """The green announcement strip; the text runs twice so the scroll loops without a gap."""
        parts = []
        for item in self.home["ticker"]:
            parts.append(f'<span>{self.home_link(item["href"], item["label"], root)}</span>' if item["href"]
                         else f"<span>{linkify(item['label'])}</span>")
        line = "".join(parts)
        return f'<div class="ticker-line">{line}</div><div class="ticker-line" aria-hidden="true">{line}</div>'

    def footer(self, root):
        foot = self.home["footer"]
        rows = []
        for row in foot["important"]:
            rows.append("<p>" + join_pieces(
                [esc(p["text"]) if "text" in p else self.home_link(p["href"], p["label"], root) for p in row]) + "</p>")
        quick = "".join(f"<li>{self.home_link(q['href'], q['label'], root)}</li>" for q in foot["quick"])
        logos = "".join(f'<li><img src="{root}assets/img/home/{esc(l["file"])}" alt="{esc(l["alt"])}" '
                        f'width="{l["width"]}" height="{l["height"]}" loading="lazy"></li>' for l in foot["logos"])
        heads = [esc(h) for h in foot["headings"]]
        return (f'    <div class="footer-col wide"><h2>{heads[0]}</h2>{"".join(rows)}</div>\n'
                f'    <div class="footer-col"><h2>{heads[1]}</h2><ul>{quick}</ul></div>\n'
                f'    <div class="footer-col"><h2>{heads[2]}</h2><ul class="footer-logos">{logos}</ul></div>')

    def write(self, path, title, main, section="", scripts="", root_override=None):
        rel = out_file(path)
        root = root_override or "../" * rel.count("/")
        page = self.base.substitute(
            title=esc(title), root=root, section=esc(section), hindi_name=HINDI_NAME,
            social=self.social(), menu=self.main_menu(root, section), ticker=self.ticker(root),
            main=main.replace("$root", root), footer=self.footer(root),
            copyright=esc(self.home["footer"]["copyright"]), scripts=scripts.replace("$root", root))
        # Links keep the address's %-encoding (as on vnit.ac.in); the file on disk uses the real
        # characters, which is what a browser or server looks for after decoding the link.
        out = DIST / unquote(rel)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(page, encoding="utf-8")
        self.built.append({"path": unquote(rel), "title": title, "section": section, "source_path": path})


# ---------------------------------------------------------------- content pages

def resolve_links(site, body, root):
    """Points vnit:/path/ links at our copies; links that leave the site open in a new tab."""
    def fix(m):
        href, outside = site.href(html.unescape(m.group(1)), root)
        extra = ' target="_blank" rel="noopener"' if outside else ""
        return f'<a href="{esc(href)}"{extra}>'
    return re.sub(r'<a href="([^"]*)">', fix, body)


def wrap_tables(body):
    return body.replace("<table>", '<div class="table-wrap"><table>').replace("</table>", "</table></div>")


def breadcrumbs(items):
    out = [f'<li><a href="{href}">{esc(label)}</a></li>' if href else f'<li aria-current="page">{esc(label)}</li>'
           for label, href in items]
    return '<nav class="breadcrumbs" aria-label="Breadcrumb"><ol>' + "".join(out) + "</ol></nav>"


def source_line(page):
    return (f'<p class="source">Source: {external(page["source_url"], page["source_url"])} '
            f'(fetched {esc(page["fetched"])})</p>')


def pictures_note(page):
    if page["words"] > 0 or not page.get("images"):
        return ""
    n = page["images"]
    return (f'<p class="pictures-note">This page on vnit.ac.in is made of {n} picture{"s" if n != 1 else ""}, '
            f'which this demo does not copy. {external(page["source_url"], "See them on vnit.ac.in")}.</p>\n')


def menu_children(site, path):
    """The menu entries under this page, if some menu on vnit.ac.in lists it as a heading."""
    def walk(items):
        for item in items:
            if item["href"] == "vnit:" + path and item["children"]:
                return item["children"]
            found = walk(item["children"])
            if found:
                return found
        return None
    for items in site.menus.values():
        found = walk(items)
        if found:
            return found
    return None


def empty_note(site, page, root):
    """Pages that are empty on vnit.ac.in: list their menu entries, or say plainly that they are empty."""
    if page["words"] > 0 or page.get("images"):
        return ""
    children = menu_children(site, page["path"])
    if children:
        return f'<ul class="child-pages">{site.menu_items(children, root)}</ul>\n'
    return (f'<p class="pictures-note">This page on vnit.ac.in has no text of its own. '
            f'{external(page["source_url"], "See it on vnit.ac.in")}.</p>\n')


def build_page(site, page):
    rel = out_file(page["path"])
    root = "../" * rel.count("/")
    body = (CONTENT / "pages" / f"{page['slug']}.html").read_text(encoding="utf-8")
    body = wrap_tables(resolve_links(site, body, root))
    crumbs = [("Home", "$rootindex.html")]
    sub = page.get("subsite", "/")
    if sub not in ("/", page["path"]) and sub in site.subsite_titles:
        crumbs.append((site.subsite_titles[sub], "$root" + out_file(sub)))
    if page["kind"] == "post":
        crumbs.append(("News", "$root" + out_file(NEWS_ARCHIVE)))
    crumbs.append((page["title"], None))
    date = f'<p class="post-date">{esc(page["date"])}</p>\n' if page["kind"] == "post" and page["date"] else ""
    side = site.side_menu(page, "$root")
    article = (f'  <article class="content">\n    <h1>{esc(page["title"])}</h1>\n{date}{pictures_note(page)}{empty_note(site, page, "$root")}'
               f'{body}\n{source_line(page)}\n  </article>\n')
    layout = "page-layout" if side else "page-layout single"
    main = breadcrumbs(crumbs) + f'\n<div class="{layout}">\n{side}{article}</div>'
    site.write(page["path"], page["title"], main, section=sub.strip("/") or "main")


def build_news_archive(site):
    posts = sorted((p for p in site.pages if p["kind"] == "post"), key=lambda p: (p["date"], p["title"]), reverse=True)
    groups, rows = {}, []
    for p in posts:
        groups.setdefault(p["date"][:4] or "Undated", []).append(p)
    for year, items in groups.items():
        rows.append(f'<h2>{esc(year)}</h2>\n<ul class="item-list">')
        rows += [f'<li><a href="$root{out_file(p["path"])}">{esc(p["title"])}</a>'
                 f'<span class="meta">{esc(p["date"])}</span></li>' for p in items]
        rows.append("</ul>")
    main = (breadcrumbs([("Home", "$rootindex.html"), ("News", None)]) +
            f'\n<h1>News</h1>\n<p class="notice-count">{len(posts)} news posts from vnit.ac.in, newest first.</p>\n'
            + "\n".join(rows))
    site.write(NEWS_ARCHIVE, "News", main, "news")


# ---------------------------------------------------------------- home page (from the fresh copy of vnit.ac.in's home page)

def picture(item, css="", lazy=True):
    """An <img> for a picture from assets/img/home/, with the official alt text and its real size."""
    cls = f' class="{css}"' if css else ""
    loading = ' loading="lazy"' if lazy else ""
    return (f'<img{cls} src="assets/img/home/{esc(item["file"])}" alt="{esc(item["alt"])}" '
            f'width="{item["width"]}" height="{item["height"]}"{loading}>')


def home_lists(site, items):
    return "\n".join(f"      <li>{site.home_link(i['href'], i['label'], '')}</li>" for i in items)


def home_slides(site):
    slides, dots = [], []
    total = len(site.home["slides"])
    for n, slide in enumerate(site.home["slides"]):
        caption = f'<p class="slide-caption">{esc(slide["caption"])}</p>' if slide["caption"] else ""
        slides.append(f'          <li class="slide" aria-roledescription="slide" aria-label="{n + 1} of {total}">'
                      f'<div class="slide-picture">{picture(slide, lazy=n > 0)}</div>{caption}</li>')
        dots.append(f'        <button type="button" class="slider-dot" aria-label="Show photo {n + 1}"></button>')
    return "\n".join(slides), "\n".join(dots)


def home_updates(site):
    new = '<img class="new-badge" src="assets/img/home/new.png" alt="new" width="38" height="23">'
    return "\n".join(f"    <li>{site.home_link(i['href'], i['label'], '')}{new if i['new'] else ''}</li>"
                     for i in site.home["news_updates"]["items"])


def home_icon_boxes(site):
    out = []
    for box in site.home["icon_boxes"]:
        href, outside = site.home_href(box["href"], "")
        extra = ' target="_blank" rel="noopener"' if outside else ""
        out.append(f'    <li><a href="{esc(href)}"{extra}><span class="icon-circle">{icon(box["icon"])}</span>'
                   f'<span class="icon-label">{esc(box["label"])}</span></a></li>')
    return "\n".join(out)


def card_items(site, items):
    out = []
    for item in items:
        date = f'<span class="card-date">📅 {esc(item["date"])}</span>' if item["date"] else ""
        out.append(f"<li>{site.home_link(item['href'], item['label'], '')}{date}</li>")
    return "".join(out)


def news_card(site, card, kind):
    return (f'    <article class="home-card">{picture(card["picture"], "card-picture")}'
            f'<h2 class="card-title {kind}">{esc(card["title"])}</h2>'
            f'<ul class="card-list {kind}">{card_items(site, card["items"])}</ul>'
            f'<p class="card-more">{site.home_link(card["more"]["href"], card["more"]["label"], "")}</p></article>')


def social_card(site, social):
    videos = "".join(f'<a class="video-box" href="{esc(v)}" target="_blank" rel="noopener">'
                     f'<span class="video-play">{icon("play")}</span><span class="video-label">Watch on YouTube</span></a>'
                     for v in social["videos"])
    follow = "".join(f'<li>{site.home_link(l["href"], l["label"], "")}</li>' for l in social["links"])
    return (f'    <article class="home-card social-card"><h2 class="social-title">{esc(social["title"])}</h2>'
            f'<div class="videos">{videos}</div><ul class="follow-list">{follow}</ul></article>')


def home_cards(site):
    cards = site.home["cards"]
    return "\n".join([news_card(site, cards["news"], "news"), news_card(site, cards["events"], "events"),
                      social_card(site, cards["social"])])


def home_photo_cards(site):
    out = []
    for card in site.home["photo_cards"]:
        title = site.home_link(card["href"], card["title"], "") if card["href"] else esc(card["title"])
        items = "".join(f'<li>{esc(i["number"])} {site.home_link(i["href"], i["label"], "")}</li>' for i in card["items"])
        out.append(f'    <li class="photo-card">{picture(card["picture"])}<div><h2>{title}</h2><ul>{items}</ul></div></li>')
    return "\n".join(out)


def home_carousel(site):
    items = site.home["carousel"]
    slides = "\n".join(f'        <li class="slide">{picture(p)}</li>' for p in items)
    dots = "\n".join(f'      <button type="button" class="slider-dot" aria-label="Show picture {n + 1}"></button>'
                     for n in range(len(items)))
    return slides, dots


def home_stats(site):
    return "\n".join(f'    <li><span class="stat-number">{int(s["number"]):,}</span>'
                     f'<span class="stat-label">{esc(s["label"])}</span></li>' for s in site.home["stats"]["items"])


def home_ranking(site):
    return "\n".join(f'    <li><h3>{esc(r["title"])}</h3>{picture(r["picture"])}</li>'
                     for r in site.home["ranking"]["items"])


def build_home(site):
    template = Template((TEMPLATES / "home.html").read_text(encoding="utf-8"))
    home = site.home
    slides, slide_dots = home_slides(site)
    carousel, carousel_dots = home_carousel(site)
    main = template.substitute(
        left_links=home_lists(site, home["left_links"]), right_links=home_lists(site, home["right_links"]),
        slides=slides, slide_dots=slide_dots,
        updates_title=esc(home["news_updates"]["title"]), updates=home_updates(site),
        icon_boxes=home_icon_boxes(site), cards=home_cards(site),
        photo_cards_background=home["backgrounds"]["photo cards background"], photo_cards=home_photo_cards(site),
        carousel=carousel, carousel_dots=carousel_dots,
        stats_background=home["backgrounds"]["stats background"], stats_title=esc(home["stats"]["title"]),
        stats=home_stats(site), ranking_title=esc(home["ranking"]["title"]), ranking=home_ranking(site))
    site.write("/", "Home", main, "home")


# ---------------------------------------------------------------- notices, 404

def build_notices(site):
    template = Template((TEMPLATES / "notices.html").read_text(encoding="utf-8"))
    counts = {}
    for n in site.notices:
        counts[n["category"]] = counts.get(n["category"], 0) + 1
    filters = ['    <button class="filter" type="button" data-category="all" aria-pressed="true">All</button>']
    filters += [f'    <button class="filter" type="button" data-category="{esc(c)}" aria-pressed="false">{esc(c)}</button>'
                for c, _ in sorted(counts.items(), key=lambda kv: -kv[1])]
    rows = []
    for n in site.notices:
        path = norm_url(n["found_on"]).replace("https://vnit.ac.in", "")
        page = site.by_path.get(path)
        where = (f'<span class="found-on">Listed on: <a href="$root{out_file(path)}">{esc(page["title"])}</a></span>'
                 if page else "")
        rows.append(f'<tr data-category="{esc(n["category"])}"><td>{esc(n["date"])}</td>'
                    f'<td>{external(n["url"], n["title"])}{where}</td><td>{esc(n["category"])}</td></tr>')
    main = template.substitute(filters="\n".join(filters), count=len(rows), rows="\n".join(rows))
    site.write(NOTICES, "Notices", main, "notices", scripts='<script src="$rootassets/js/notices.js"></script>\n')


def build_404(site):
    main = ('<h1>Page not found</h1>\n<p>This page is not part of the demo site.</p>\n'
            '<p><a class="button" href="$rootindex.html">Go to the home page</a> '
            '<button class="button secondary" type="button" data-open-assistant>Ask the VNIT Assistant</button></p>')
    site.write("/404.html", "Page not found", main, "404", root_override="/site/")


def copy_assets():
    shutil.copytree(HERE / "assets", DIST / "assets")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    site = Site()
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir()
    copy_assets()
    for page in site.pages:
        if page["path"] != "/":
            build_page(site, page)
    build_news_archive(site)
    build_notices(site)
    build_home(site)
    build_404(site)
    (DIST / "sitemap.json").write_text(json.dumps(site.built, indent=1, ensure_ascii=False), encoding="utf-8")
    posts = sum(1 for p in site.pages if p["kind"] == "post")
    print(f"Built {len(site.built)} pages into dist/ ({posts} news posts, {len(site.menus)} menus)")


if __name__ == "__main__":
    main()
