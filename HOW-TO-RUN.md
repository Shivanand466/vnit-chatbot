# How to run the VNIT chatbot

A plain-language guide for starting the chatbot, demoing it, and fixing common problems.

---

## 1. One-time setup: your Groq key

The chatbot uses **Groq** (a free AI service) to write its answers. It needs a key, which works like a password.

The two old keys were pasted into a chat, so treat them as leaked. Do this once:

1. Go to **https://console.groq.com/keys** and log in.
2. **Delete both old keys** (click the bin icon next to each).
3. Click **Create API Key**, name it `vnit-chatbot`, and copy the key.
4. Open **Notepad**, paste the key (just the key, on one line), and save it as:
   `C:\Users\shiva\groq-key.txt`
   (In the Save dialog, set "Save as type" to **All files**.)

Never paste keys into chats, emails or code. Keep them only in these files:

| File | What it's for |
|---|---|
| `C:\Users\shiva\groq-key.txt` | Groq key, used to write answers |
| `C:\Users\shiva\vnit-secrets.txt` | Google Drive key, used only when refreshing documents |

---

## 2. Start the chatbot

1. Open the folder `VNIT-Website-Chatbot\vnit-chatbot`.
2. **Double-click `start_chatbot.bat`.**
3. A black window opens (that's the server; **leave it open**).
4. It loads the AI search models (about 30 seconds), then the chat page opens in your browser by itself at `http://127.0.0.1:8000/`.
5. Type a question and click **Ask**. Answers take a few seconds.

**To stop:** close the black window.

Each answer shows:
- **Sources**: the web pages or documents it used (click to check them). The small numbers in the answer, like ¹ or ², match the numbered sources.
- **How I found this**: click it to see every step the chatbot took: what it searched, whether it opened a specific document or did a calculation, and what the checker found.
- **A green ✓ badge** ("4 figures checked against sources") means every number, date, email and phone number in the answer was found in the documents it read. An **orange ⚠ badge** means something could not be confirmed, and the answer says so.
- **mode**: `agent (...)` means the AI agent wrote the answer (the normal case). `llm (...)` means the agent couldn't run and the answer was written in one simpler step. `extractive (...)` means the AI couldn't be reached at all (no key, no internet), so it shows the best matching passages instead.

Most answers take a few seconds. A question where the chatbot decides it needs to look further can take **up to about a minute**, because the free Groq plan only allows a certain amount of AI use per minute and the chatbot waits for it rather than fail. The page says "Looking further…" while that happens.

---

## 2a. Start version 2 (the one like Claude or ChatGPT)

Since 24 Nov, version 2 is the main version: `start_chatbot.bat` (port 8000) starts it too. The steps below use its own launcher on port 8001.

1. Open the folder `VNIT-Website-Chatbot\vnit-chatbot`.
2. **Double-click `start_chatbot_v2.bat`.** A black window opens (leave it open); after about 30 seconds the chat page opens at `http://127.0.0.1:8001/`.
3. For the website demo with version 2 in the corner of every page, double-click **`start_website_v2.bat`** instead (opens `http://127.0.0.1:8001/site/`).

To show version 1's behaviour, start with `AGENT_V2=off` set (it gives v1's exact answers), or check out the git tag `v1-final`.

What is different on the page:
- The answer **appears word by word**, and above it you see what the chatbot is doing ("Searching VNIT's documents…", "Opening: …", "Plan: 1. … 2. …"). When it finishes, those steps fold into "How I found this".
- While it works, the round button is a **■ Stop** button.
- Under each answer: **Copy**, **Regenerate** (ask again), 👍/👎, and 2-3 **suggested next questions** to click. Under your last question: **Edit**.
- **New chat** (top right) starts again and forgets your details.
- It remembers the conversation, so "how do I pay it?" or "which of those is cheaper?" work.
- It can **compare** (a table), **summarise** a notice, **explain** steps, **draft** an email to an office, and answer in **Hindi, Marathi or Hinglish**.

**A 6-click demo:**
1. Start `start_chatbot_v2.bat`.
2. Ask *"What is the yearly tuition fee for B.Tech and for B.Arch in the OPEN category, and what is the hostel fee for first year B.Tech girls for Winter 2026?"* and watch the steps stream: the plan, the lookups, then the answer.
3. Ask another question and click **■ Stop** while the steps are showing.
4. Ask *"Compare the yearly tuition fees for B.Tech and B.Arch"*: the answer is a table.
5. Ask *"Write an email to the hostel office asking for a fee extension"*: a draft with the hostel office's real email address, marked "Draft — check before sending."
6. Ask the first question in Hindi: *"बी.टेक लड़कियों की पहले वर्ष की हॉस्टल फीस कितनी है? विंटर 2026"*.

**About the free allowance:** version 2 takes more steps for hard questions, so it uses about 2-3 times as much of the daily Groq allowance as version 1 on those, and they can take 1-3 minutes (the steps on screen show it working). Version 2 uses the same models as version 1, so **while the ablations are still running, a demo of either version spends their allowance**. To try version 2 without touching it, open `start_chatbot_v2.bat` in Notepad and remove `REM ` from the line `REM set "AGENT_MODEL=qwen/qwen3.8-27b" ...`: version 2 then uses a different free model with its own allowance.

**To see the page without spending any allowance at all** (for example to rehearse), start it with a pretend AI that answers by quoting the documents:
```
cd vnit-chatbot
set AGENT_FAKE_LLM=on
%USERPROFILE%\anaconda3\python.exe -m uvicorn api.main:app --port 8001
```
Its answers are labelled `agent v2 (fake-llm)` and are only for showing the interface.

`AGENT_V2=off` makes version 2 behave exactly like version 1.

### The answer memory

When a question has been answered once, the same question is answered again instantly from memory, with an **"Answered from memory · checked still current"** badge and an **"Ask again fresh"** button. It reuses a saved answer only if the documents it used are unchanged, a quick search finds no newer document on the topic, and the answer is recent (3 days for fees and dates, 30 days otherwise). It only works when an AI is set up (a Groq key, or the pretend AI), and `check_answers.py` never uses it. In Git Bash, from the `pipeline` folder:

| Command | What it does |
|---|---|
| `~/anaconda3/python.exe answer_cache.py --stats` | Shows how many answers are saved, how often they were reused, and why old ones stopped being used. |
| `~/anaconda3/python.exe answer_cache.py --clear` | Forgets every saved answer. |
| `~/anaconda3/python.exe answer_cache.py --clear-topic fees` | Forgets the saved answers on one topic (fees, hostel, calendar, scholarship, admission, placement, people, ...). |

If VNIT publishes an important new notice, the memory notices it by itself; `--clear` is only a backstop. `ANSWER_CACHE=off` switches the memory off.

## 2b. Showing it on a phone (optional)

Double-click **`start_public_link.bat`** instead. It starts the chatbot and prints a temporary web address ending in `.trycloudflare.com` that anyone can open, including on a phone. Keep both windows open; close them to take it offline. You get a new address each time, so start it shortly before the demo.

---

## 3. Good questions for a demo

These were checked against the real sources and answered correctly in testing:

| Question | Correct answer |
|---|---|
| How many undergraduate students does Civil Engineering enroll annually? | 120 per year |
| Tell me about the 5G lab and when was it announced | Announced 27 Oct 2023 at IMC-23 |
| What specializations does the Electrical Engineering M.Tech offer? | Integrated Power Systems; Power Electronics & Drives |
| Who is the current Director of VNIT? | Prof. (Dr.) Prem Lal Patel |
| What is the email of the Dean (Academic)? | deanacd@vnit.ac.in |
| When was the Mechanical Engineering department established? | 1960, with the institute |
| What tuition fee do SC/ST B.Tech students pay? | Nil |
| What is the yearly tuition fee for B.Tech students in the OPEN category? | ₹1,25,000 per year |
| What is the hostel fee for first year B.Tech boys for the Winter 2026 session? | ₹32,150 |
| When are the end semester exams for first year B.Tech in Winter 2026? | 7 to 15 December 2026 |
| How much money does the Kotak Kanya Scholarship give per year? | ₹1.5 lakh |
| What is the last date to apply for the IDFC FIRST Bank Engineering Scholarship? | 20 September 2026 |
| When do classes start for first year B.Tech students in Winter 2026? | 19 August 2026 |

Tip: ask one clear question at a time and mention the programme and year (e.g. "first year B.Tech", "Winter 2026"). The chatbot uses that to pick between near-identical documents, such as the 19 hostel fee sheets.

Also show one question it **can't** answer (for example: *"What is the hostel wifi password?"*, or *"What was the hostel fee in 2015-16?"*). It says the information isn't in its sources instead of making something up. That's the most important feature: examiners like seeing that it doesn't hallucinate.

**Show a follow-up too.** Ask *"What is the hostel fee for first year B.Tech boys for the Winter 2026 session?"*, then just *"and for girls?"*. The answer changes to ₹32,650, and a line above it says "Understood as: What is the hostel fee for first year B.Tech girls…" — so the examiner can see the chatbot's own interpretation rather than taking it on trust.

**Show that it is agentic.** This is the part to point at when asked "how is this an agent and not just a chatbot?":

1. Ask *"What is the total tuition fee for all four years of B.Tech for an OPEN category student?"* The documents only give the yearly fee (₹1,25,000), so the chatbot has to work out ₹5,00,000 itself. Open **How I found this**: you'll see it either used its calculator or wrote the calculation out, and the checker confirmed the figures.
2. Ask *"What is the hostel fee for first year B.Tech girls for the Winter 2026 session?"* and open **How I found this**. Sometimes it answers straight from its first search; sometimes it decides the first search wasn't enough and *opens the hostel admission document* to look inside it. Either way the steps are listed.
3. Ask *"What is the hostel wifi password?"* The steps show it searched again with different words before saying it couldn't find it, rather than giving up after one try or making something up.

In one sentence for examiners: *it decides for itself whether it has enough information, uses tools (search again, open a specific document, calculate) when it doesn't, and checks every figure in its answer against the documents before showing it.*

**The 👍/👎 buttons** under each answer save the rating to `data/feedback/feedback.jsonl`. If you let classmates use the chatbot for a few days before your demo, that file becomes real evidence for your report. To see the numbers:

```
cd pipeline
python feedback_summary.py
```

It prints how many ratings there are, how many were helpful, and lists the questions people marked **not** helpful — read those before the demo, since they tell you which questions to avoid or fix.

---

## 4. If something goes wrong

| What you see | What to do |
|---|---|
| The black window flashes and closes | Right-click `start_chatbot.bat` → *Edit*: check the Python path. Or ask for help with the error text. |
| "address already in use" | The chatbot is already running in another black window. Close all of them and try again. |
| Answers say `mode: extractive (no GENAI_API_KEY set)` | The key file is missing. Redo section 1, step 4. |
| `mode: extractive (LLM call failed: 401 ...)` | The key is wrong or deleted. Create a new one (section 1). |
| `mode: extractive (LLM call failed: 429 ...)` | Too many questions too fast for the free plan. Wait a minute. |
| No wifi at the venue | It still works in `extractive` mode (shows passages, not written answers). Consider using a phone hotspot. |
| The page says it can't reach the server | Check the black window is still open, then reload `http://127.0.0.1:8000/`. |
| "Too many questions - please wait a minute" | A safety limit (10 questions per minute per person). Wait a minute. |
| Answers say `mode: llm (...)` and the steps say "The agent could not run" | The free AI allowance was used up for the moment. The answer is still real, just written in one simpler step. Wait a minute between questions during a demo. |
| You want the old, simpler behaviour for a demo | Before starting, add the line `set AGENT_MODE=off` to `start_chatbot.bat` just above the line that starts with `"%PY%" -m uvicorn`. Remove it to get the agent back. |

---

## 5. Updating the chatbot's knowledge (optional, advanced)

The chatbot only knows what was downloaded. To refresh it later, open **Anaconda Prompt**, then:

```
cd C:\Users\shiva\OneDrive\Desktop\LIBRARY\FYP\VNIT-Website-Chatbot\vnit-chatbot\pipeline

REM 1. Refresh website pages
python recrawl.py

REM 2. Find and read new documents (notices, fee sheets...) - slow: 1 to 10 minutes per document
REM    discover-crawl looks at the website project's saved full crawl (..\..\vnit-website\crawl)
REM    and only ADDS new documents to the list; it never rewrites what is there.
%USERPROFILE%\.venvs\vnit-pdf\Scripts\python.exe ingest_documents.py discover-crawl
%USERPROFILE%\.venvs\vnit-pdf\Scripts\python.exe ingest_documents.py plan --only-new
%USERPROFILE%\.venvs\vnit-pdf\Scripts\python.exe ingest_documents.py convert --only-new

REM 3. Rebuild the search index
python chunk.py
python build_index.py
python build_facts.py

REM 4. Check quality (no key needed)
python evaluate.py
python fact_ranks.py
python chunk_ranks.py
python evidence_check.py
python test_agentic.py
set GENAI_API_KEY=<paste key here only in this window>
python check_answers.py
```

**About step 2.** Use `discover-crawl`, not the older `discover`: `discover` only looks at the 81 pages of the first crawl and rewrites the document list from scratch. `discover-crawl` reads the pages the website project saved (no downloading of pages), finds the documents they link to about fees, calendars, hostels, scholarships, placements and rules, and adds only the new ones (their list goes in `data/documents/added_<date>.json`). `convert --only-new` then converts just those, newest first. It is safe to stop: finished documents are kept, and running it again carries on. On 20 Nov it was stopped after 4 hours with 62 of 116 still to do, so the same command picks those up. It needs the Google Drive key (`C:\Users\shiva\vnit-secrets.txt`). After it, rebuild (step 3) and run the checks (step 4). If `chunk_ranks.py` or `evidence_check.py` gets worse, move the new documents that cost the answers into `data/raw_new_docs_held/` and rebuild, as `EXPERIMENTS-LOG.md` §34 did. **Don't do this while the measurements (`run_ablations.sh`) are running**: they need the index to stay as it is.

`test_agentic.py` checks the agent's tools, the figure checker and the agent's decision loop. It needs no key and no internet, takes about ten minutes (one test asks all 100 test questions without the AI), and should print `112/112 passed`: version 1's 73 tests plus version 2's 39 (`test_agent_v2.py`, memory, the loop, the new tools, task types, languages and streaming, all with a pretend AI). `python test_agentic.py --v1-only` with `AGENT_V2=off` runs only version 1's 73.

`check_answers.py` asks the 105 test cases through the agent. A full run needs about 450,000 tokens, more than two days of the free plan's daily allowance, so ask a few at a time with `--only <part of a name>` (for example `--only hostel_fee`). To measure the older, simpler pipeline on the same questions, add `--pipeline oneshot`. If the free plan's **daily** limit runs out part-way (the end of the output warns you), run the same command again the next day with `--resume` added: it only re-asks the questions that didn't get a real answer.

---

## 6. What's in the folder

| Folder / file | What it is |
|---|---|
| `start_chatbot.bat` | Double-click to start |
| `frontend/index.html` | The chat page (version 2: streaming, Stop, Copy, Regenerate, suggestions) |
| `start_chatbot_v2.bat`, `start_website_v2.bat` | Start version 2 on port 8001 |
| `pipeline/agent_loop.py`, `memory.py`, `language.py` | Version 2's agent loop, conversation memory, and Hindi/Marathi/Hinglish |
| `pipeline/fake_llm.py` | A pretend AI for showing the page without the free allowance (`AGENT_FAKE_LLM=on`) |
| `api/main.py` | The small server that answers questions |
| `pipeline/` | Everything that collects the website, reads documents and finds answers |
| `data/raw/` | The collected text: web pages and `doc_*.txt` documents (this is what is searched) |
| `data/processed/` | The search index built from that text |
| `data/documents/` | List of all documents found, and which were used or skipped |
| `APPLICATION.md` | Technical description of how it all works |
