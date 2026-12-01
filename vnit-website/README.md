# VNIT website, with the VNIT Assistant built in (student project demo)

A copy of the whole VNIT Nagpur website: every page vnit.ac.in lists, including each department's and section's own sub-site, at the same addresses and with the same menus. The VNIT Assistant chatbot is a floating chat window on every page.

**This is a demo, not the official VNIT website.** Every page says so in a banner at the top and links to the real site, https://vnit.ac.in. Every page is marked `noindex` so search engines leave it out. Every content page ends with a "Source" line linking to the vnit.ac.in page it was copied from. There are no logins, forms or payments, and no VNIT logo or photos.

Final-year project by Avinav, Nikhil, Shivanand and Vaibhav.

## How to run

1. **On this laptop:** double-click `vnit-chatbot\start_website.bat`. It starts the chatbot (version 2, the `main` branch) and opens the site.
   - Keep the black window open.
   - After about 30 seconds the site opens at `http://127.0.0.1:8000/site/`.
   - The orange chat button is in the bottom-right corner of every page.
   - The chatbot's own chat page is at `http://127.0.0.1:8000/`.
2. **On a phone, or for examiners:** double-click `vnit-chatbot\start_public_link.bat`, then add `/site/` to the end of the `.trycloudflare.com` link it prints.
3. **To rebuild after changing anything** (in Git Bash):
   ```
   cd vnit-website
   ~/anaconda3/python.exe build_site.py
   ```
   The server shows the new pages straight away; just refresh the browser.

Without a Groq key the chatbot still works, but in "extractive" mode: it shows the best matching passage instead of writing an answer. `start_website.bat` loads the key from `%USERPROFILE%\groq-key.txt`, the same way `start_chatbot.bat` does.

You can also open `dist\index.html` straight from the folder, without the server. The site works, and the chat button looks for the chatbot at `http://127.0.0.1:8000`.

## How it is built

Three steps, each a script. Nothing on the site is written by hand.

| Step | Script | Writes |
|---|---|---|
| 1. Fetch every page | `tools/crawl_site.py` | `crawl/html/` (each page's HTML, gzipped) and `crawl/manifest.json` |
| 2. Keep each page's own content, and the menus | `tools/extract.py` | `content/site.json`, `content/pages/`, `content/menus.json`, `content/skipped.json` |
| 3. Build the site | `build_site.py` | `dist/`: one folder per page, at the same address as on vnit.ac.in, plus `sitemap.json` |

The notice list (`/notices/`) still comes from the chatbot's documents (`tools/notices.py`).

**The home page** looks like vnit.ac.in's own home page, section by section and in the same order (the link lists either side of the photo slider, News and updates, the icon row, the news, events and social-media cards, the six photo cards, the congratulations carousel, Stats & figures, VNIT Ranking, and the footer). It is built from a fresh copy of the official home page, in three more scripts:

| Script | What it does |
|---|---|
| `tools/fetch_home.py` | Fetches the official home page politely (robots.txt, one request a second) into `crawl/html/home-<date>.html.gz`, added to the crawl manifest so the faithfulness check can trace its text, and its stylesheets into `crawl/home-css/` (for study only) |
| `tools/home_images.py` | Downloads the pictures the home page itself shows (logo, slider photos, card photos, carousel banners, ranking and scheme logos, two background patterns) into `assets/img/home/`, resized to at most 1920 px wide, and writes `assets/img/home/manifest.json` with each picture's source URL on vnit.ac.in, its alt text, size and where it appears. 50 files, 9.9 MB. Nothing is loaded from vnit.ac.in when the site runs, so it works offline. |
| `tools/home_content.py` | Takes each section's text, links and pictures out of that copy into `content/home.json`, which `build_site.py` builds the page from; nothing on it is typed by hand |

The header, the green announcement strip and the footer of every page are the official ones too. The slider (`assets/js/site.js`) moves every 5 seconds, stops while the pointer or keyboard is on it and while the tab is hidden, has previous/next buttons and dots, and doesn't move at all for visitors who ask their system for reduced motion. What is ours and stays: the demo banner at the very top, the "Ask the VNIT Assistant" button under the slider, the floating assistant button and the footer credit. The official web fonts, language box, search icon and embedded YouTube players are not copied (they load from other sites); `checks/reference/HOME-LAYOUT.md` describes the official page, and `tools/compare_home.py` puts ours beside it.

**Step 1, the crawl.** The crawler finds pages in vnit.ac.in's own WordPress sitemaps: the main site plus 17 sub-sites (sections such as Academics, Hostel and T&P, and departments such as CSE and Civil). The departments without a sitemap (Mining, CVLSI, Architecture, Physics, Metallurgy) are found by following their links. It obeys robots.txt, waits a second between pages and can be stopped and resumed. The crawl of 2026-11-19 saved 1,628 pages; 22 addresses failed, almost all of them pages vnit.ac.in itself reports as missing (404).

**Step 2, extraction.** For each page the extractor keeps only the page's own content (headings, paragraphs, lists, tables, links) and drops the site header, footer, scripts, images, forms and sliders' duplicate copies. Text is never changed. It also brings back what the plain text crawl lost: tab contents, and the real numbers behind animated counters ("Faculty 22", not "Faculty 0"). It copies the main menu and each sub-site's own menu with all their levels. Pages left out, each with its reason in `content/skipped.json`:
- 48 that redirect to (or are the same as) another page;
- 18 pages of a WordPress theme's demo content left installed in the Civil sub-site (placeholder text about an imaginary city, example.com addresses);
- 2 pages that list named candidates (privacy);
- 1 test post ("test09.11.26").

**Step 3, the build.** `build_site.py` puts each page at its real address (`vnit.ac.in/engineering/cse/faculty/` becomes `dist/engineering/cse/faculty/index.html`) with the real main menu, the sub-site's own menu at the side, breadcrumbs and a Source line. Links between copied pages stay on the demo site; links to pages that were not copied (and to PDFs) go to vnit.ac.in. It uses the Python standard library only: no installs, no web fonts, no CDNs, so it works offline.

Things the demo does not copy, on purpose:
- **VNIT's logo and photos.** 22 pages on vnit.ac.in are only pictures (mostly newspaper clippings); their copy says how many pictures there are and links to the original.
- **Empty pages.** 69 pages are empty on vnit.ac.in itself (menu headings such as "Administration"); their copy says so and links to the original.
- **Logins, forms and payments.** Online Payment, e-Samarth and e-Office link to the real portals.

Templates are in `templates/` (Python `string.Template`). Styles are in `assets/css/site.css` (the home page's rules in their own section) and `assets/css/vnit-assistant.css`. Scripts are in `assets/js/`: `site.js` runs the menu and the sliders, `notices.js` runs the notice search, and `vnit-assistant.js` is the chat widget.

### To refresh the copy from vnit.ac.in

```
cd vnit-website
~/anaconda3/python.exe tools/crawl_site.py           # about 3 hours for a full crawl; resumable
cd tools && ~/anaconda3/python.exe extract.py && cd ..   # about 12 minutes
~/anaconda3/python.exe tools/notices.py
~/anaconda3/python.exe tools/fetch_home.py           # the home page: a fresh copy, its pictures, its content
~/anaconda3/python.exe tools/home_images.py
~/anaconda3/python.exe tools/home_content.py
~/anaconda3/python.exe build_site.py                 # under a minute
~/anaconda3/python.exe tools/check_faithful.py       # must say 0 not found in the crawl
```
The crawler skips pages it already saved. To fetch everything fresh, move `crawl/` to `_trash/` first.

## How the chat widget finds its server

`assets/js/vnit-assistant.js` picks its server from the first of these that applies:
1. `window.VNIT_ASSISTANT_API`, if a page sets it;
2. the same server, when the site is served under `/site/` (by `start_website.bat` or the public link), so no extra setup is needed;
3. `http://127.0.0.1:8000` otherwise (for example, `dist/index.html` opened from the folder).

On that server it asks `/ask/stream` first, which sends the answer as it is written. If the server has no `/ask/stream` (an older chatbot), it asks `/ask` and shows the whole answer at once.

If no server answers, it says: "The VNIT Assistant isn't running. Start it with start_website.bat."

The widget does everything the chatbot's own chat page does:
- the answer written word by word, with the steps it is taking shown live ("Searching VNIT's documents…"), and a **Stop** button;
- **Copy** and **Regenerate** under each answer, suggested next questions, and tables;
- follow-up questions: it sends the last few questions and answers, so "how do I pay it?" works, with "Understood as";
- clarifying buttons that remember your choice, and "Clear my details";
- numbered sources and "How I found this";
- the ✓/⚠ figure check and 👍/👎 feedback;
- an "Answered from memory · checked still current" badge when the chatbot reused an earlier answer it checked is still current, with an **Ask again fresh** button.

**The panel's buttons.** Next to the close button (×) are **Minimise** (–), which folds the panel into a small "VNIT Assistant" bar at the bottom right (a dot appears on it if an answer arrives meanwhile; an answer being written carries on), and **Maximise** (□), which fills the window below the demo banner with the chat in a readable centre column. Click the bar to bring the panel back as it was. **Esc** first returns a maximised panel to normal size, and closes it on the second press. On phones the panel is already full screen, so Maximise is hidden. All three are real buttons with labels, reachable with Tab.

The conversation is kept in memory only, never in cookies or storage, so it starts again when you open another page. Only the panel's state (closed, normal, minimised or maximised) is remembered for the tab, so it stays the same from page to page.

## Checks

```
~/anaconda3/python.exe tools/check_links.py     # every link inside the site leads to a page that exists
~/anaconda3/python.exe tools/check_pages.py     # every page: the banner first in <body>, noindex, footer credit, one <h1>, a Source line, no <form>
~/anaconda3/python.exe tools/check_faithful.py  # every piece of text is found in the HTML vnit.ac.in sent for that page
~/anaconda3/python.exe tools/smoke_test.py      # needs the chatbot server on port 8010; uses no Groq quota without a key
~/anaconda3/python.exe tools/widget_keys.py     # the panel's buttons with real key presses (server on 8010)
~/anaconda3/python.exe tools/compare_home.py    # ours beside the official home page, into checks/compare/ (server on 8010)
bash tools/shot.sh <page> <name.png> <width> <height>   # a screenshot with headless Edge (tools/shot.py)
```
All three Python checks report zero problems (1,562 pages, 200,244 pieces of text). `tools/widget_states.html`, opened in a browser, drives the panel's states by hand.
