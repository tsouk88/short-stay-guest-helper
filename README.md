# Guest reply assistant for small holiday rentals

A multilingual assistant that drafts replies to guest messages for a holiday rental host, with the host approving every reply to a question before it is sent. Guests write on Telegram in their own language; the host reads and answers in Greek.


https://github.com/user-attachments/assets/a5d0e496-0108-4978-b026-c20f3f7dcf1d


*Recorded before the Reject button became "I'll reply myself" (handoff). The rest of the flow is the same.*

## The problem

On Chios, many guests are Turkish visitors who come over on the ferry from Çeşme. A small host usually speaks Greek and some English, not Turkish, and answers the same questions again and again: check-in time, Wi-Fi, parking, the nearest beach.

Tools like Base360 solve guest messaging for large property managers. This project looks at the small host instead: one or two houses, one phone, no PMS.

What it does:

- A guest scans a QR code in the house and asks a question on Telegram, in any language.
- The system drafts a reply from that house's own notes (RAG) and translates both the question and the draft into Greek for the host.
- For food questions it also searches restaurant menus, through an MCP server, and says when a restaurant needs a car from the house.
- The host approves, replies with their own text in Greek, or hands the question off ("I'll reply myself"). A Greek edit is translated into the guest's language and comes back to the host for a second approval. A handoff sends the guest a fixed note in their language and keeps the message open, so the host can reply later the same way.
- After a handoff the conversation belongs to the host: the guest's next messages arrive translated, without a draft, until the host hands it back with one button or two hours pass.
- A guest can also send photos of a restaurant menu and get the dishes in their own language. The host gets the same photos and dishes, and can approve them so they join the restaurant menus.
- **No answer to a question reaches the guest until the host has seen the exact text being sent.** Menu photos are the one exception (see below).

## How it works

```
Guest (Telegram)                                              Host (Telegram)
      │                                                             ▲   │
      ▼                                                             │   ▼
 guest_bot.py ──POST /message──► FastAPI ──INSERT──► Postgres ◄── host_bot.py ──POST /decision──► FastAPI
      ▲                                                 ▲  │
      │ delivers status='sent' rows                     │  │ claim (FOR UPDATE SKIP LOCKED)
      └─────────────────────────────────────────────────┘  ▼
                                                        worker.py ── LangGraph
```

The LangGraph flow for one message:

```
START ─(host has the conversation)─► translate_question ──► wait_for_approval
  │
  ▼
retrieve_context → find_food → generate_draft → check_draft ─(unknown link/price/phone, first try)─► generate_draft
                       │                          │
              menu server (MCP)                   ▼
                                translate_for_owner → wait_for_approval (interrupt)
                                                            │
                     approve, or edit by a Greek guest ─────┼────► send_reply
                     edit for a non-Greek guest ──► translate_edit ──► wait_for_approval (again)
```

- **Postgres is the single source of truth.** API, worker and both bots are separate processes that only talk through the `messages` table (an outbox). The worker is the only owner of the graph; the API and the bots never call the model.
- **The graph pauses at a LangGraph `interrupt` with a Postgres checkpointer.** A message can wait hours for the host, and the worker resumes it from a different process with `Command(resume=...)`.
- **Decisions go through one endpoint.** Buttons in Telegram and the local web page both call `POST /decision`, which changes the status with a single conditional `UPDATE ... WHERE status = ANY(allowed) RETURNING ...`. A double click, or a web and Telegram decision racing each other, gets a 409 instead of two sends.
- **Telegram uses polling only** (`getUpdates`), so the machine needs no open inbound port.

## Design decisions

**Delivery and crashes**
- Messages are claimed with `FOR UPDATE SKIP LOCKED` and a 2-minute lease; a crashed worker's row is picked up again, and fails after 3 attempts.
- Crash points (`crash.py`) were placed before and after the model call, before and after the send, and inside the edit translation. Each was run to check what happens on restart: no lost message, no second model call where it can be avoided, and a `possible_duplicate` flag where a duplicate send cannot be ruled out.
- An unexpected crash in the worker or either bot is saved with its traceback in the `errors` table, and the host bot sends the last lines to Telegram. The same error from the same service is recorded at most once every 10 minutes: in a test where the guest bot crashed and restarted 9 times, one alert was sent. If the host bot itself is down, the alert goes out when it is back; if Postgres is down, nothing is recorded.
- Bot delivery is at-least-once: `notified_at` and `delivered_at` are set only after Telegram confirms the send.

**Several short messages in a row**
- Guests often split one question over several messages. The API stores each one immediately, and the worker waits until a Telegram guest has been quiet for 20 seconds before it claims anything from them.
- It then joins the waiting messages into the oldest row and marks the others `merged`, in the same transaction as the claim. The host gets one notification and one draft. The merged rows are kept, so a retried message is still recognised as a duplicate.

**Conversation memory**
- A follow-up like "and how much is it?" means nothing alone. Before the search, one model call rewrites it into a question that stands on its own, using the guest's chat from the last 24 hours (at most 10 messages). With no earlier messages, that call is skipped.
- The rewritten question is used only to search the notes. The draft gets the history and the guest's original words, so a bad rewrite cannot replace what the guest actually asked.
- Only replies that were really sent count as history, never unapproved drafts. Guest messages still waiting for an answer are included.
- The prompt treats the history as context, not as a source of facts: a guest's claim about an earlier promise is not confirmed.
- Only Telegram guests get history. The web test form identifies people by a typed name, so two guests with the same name would see each other's chat.

**Grounding**
- Retrieval uses pgvector with a hard `property_id` filter, so a guest in one house never gets another house's notes.
- The prompt only allows facts that are written in the notes. For anything else the draft names the topic and says the host will follow up.
- A deterministic check (`guards.py`) compares links, prices and phone numbers in the draft against the notes. If the draft contains one that is not in the notes, it is regenerated once with that item to avoid; if it still appears, it is flagged to the host in Telegram and on the web approval page.

- Prices are compared as numbers, so "10.0 €" in a menu matches "10€" in the draft, and a percentage never matches a price. The check only knows that a price exists in the notes or menus, not that it belongs to the right dish.

**Restaurants (MCP)**
- The menus live in a separate project, [restaurant-rag](https://github.com/tsouk88/restaurant-rag). Its `menu_mcp.py` exposes three MCP tools: `search_menus` returns dishes with restaurant, area and price, not a written answer; `list_restaurants` says which restaurants have a menu; `add_dishes` writes the dishes the host approved. The model that answers guests is given only `search_menus`. The other two are called from code.
- `find_food` is one step in the fixed graph. The model decides whether to call the tool and with which dish, area and type of restaurant. The results join the notes in the graph state, so the draft and the price check see them for that message only.
- The search text is always in Greek, whatever language the guest writes in. The menu server stores a Greek version of every dish for the search and returns the original line. An earlier version put Greek and English in one search text; that is one embedding, and it was worse on the English and Italian menus.
- Many restaurants have no menu we can load. They are in `data/restaurants.txt` (name, area, kind of food, Google Maps link). Code picks the ones in the area the guest asks about, or the area of the house, and adds them to the notes in random order, so the same ones are not always first. The draft may name at most three, with their links, and must not state dishes, prices or opening hours for them.
- Code, not the model, compares the restaurant's area with the area of the house (`properties` table) and adds the "needs a car" note.
- When the guest only asks where to eat, the reply names up to three restaurants near the house and asks what they would like and if they have a car, both in one message, because every reply waits for the host. The answer to that question is understood through the conversation memory.
- If the menu server is down, the guest still gets a reply, without restaurants.

**Menu photos**
- The translated dishes go to the guest without approval: they are sitting at the table with the menu in front of them, and waiting for the host would make the feature useless. The host gets a copy, and the guest's text says it was read automatically and to ask the restaurant about allergies and prices.
- `photo_worker.py` is its own process, because reading one photo can take half a minute and would hold up everyone else's questions. It waits for 20 seconds of quiet, so several pages become one reply.
- One model call per photo returns both "is this a menu?" and the dishes. A photo that is not a menu gets a fixed reply, and the host is not notified.
- The dishes are saved before anything is sent, and the sends to the guest and to the host are recorded separately. A retry does only the steps that are missing: it does not read a photo again or send the guest the same dishes twice. A stuck photo is retried after 10 minutes, and fails after 2 attempts.
- The bot asks for the name of the restaurant. Telegram opens the answer as a reply by itself, so a guest who ignores it and asks something else would also be "replying": text with a question mark or over 60 characters is handled as a normal question, and a saved name is repeated back to the guest.
- The model also says whether it could read the whole photo, and leaves a price empty instead of guessing it. If any photo was not fully read, both the guest and the host see a warning above the dishes.
- Limits: 8 photos per guest and 20 in total in 24 hours. The photo itself is never stored, and Telegram's file id is deleted once everything is sent.

**From a photo to the menus**
- Under the dishes the host gets two buttons, yes or no. After yes, they pick the area and the restaurant with buttons, or add a new restaurant with the name the guest gave or another one. The host decides whether two names are the same place.
- The approval is a row in `menu_approvals`. When there is no photo waiting, `photo_worker.py` claims an approved row, sends the dishes to the menu server and tells the host how many went in. If the menu server is down, it tries again after 10 minutes, and after the second failure the host is told.
- A dish that is already in the menu is not added twice. The names are compared without accents, capitals and extra spaces, and only the price is updated. An empty price never replaces an old one. The same dish written in another way goes in twice.
- A restaurant created from a photo is marked as partial. If a guest asks such a restaurant for a dish we have not seen, the prompt tells the model never to say that they do not have it, and to suggest asking them, with the link.
- Tried live once, with a Greek menu of 26 dishes. A menu with no Greek on it, where the names are translated first, has only been tested in parts.

**When the host takes over**
- `telegram_chats.host_until` says until when the host has the conversation. A handoff, and each reply in that conversation, sets it to two hours from now; the "assistant continues" button clears it. The time limit is there for when the host forgets to press the button.
- `POST /message` stores the result as a `host_mode` boolean on the message. A conditional edge at the start of the graph reads it and skips retrieval, drafting and checking, so the only model call before the host sees the message is the translation of the question. A message in Greek script needs none.

**Translation for the host**
- The host reads a back-translation of the exact draft that would be sent, not a separate Greek answer.
- Greek drafts (including Greeklish) skip the translation call.

**Abuse and cost**
- Before the model:
  - a per-house limit of 20 messages an hour and 100 a day (429);
  - a 1500-character limit (422);
  - long text with no spaces is treated as junk (400);
  - messages with no letters or digits, such as emoji only, are ignored.
- None of these reach the database or the host.
- The model marks off-topic requests and drafts a polite refusal. The host sees the mark and still approves it.
- Guest contact details (chat id) stay in the database and never enter the graph state or the prompt.

## Evaluation

- `evals_rag.py`: RAG cases in `evals_rag_cases.py`. They cover answerable questions, gaps in the notes, near-miss pairs (a dishwasher is not a washing machine), multi-part questions, problems, prompt injection, another house's data and off-topic requests. Each draft gets deterministic checks (`must_contain` / `must_not_contain`) and an LLM judge that labels the error type (`invention`, `over_caution`, `other`). Last run: 82/84 (28 cases × 3 runs), after the conversation memory rules were added to the prompt. The two failures were small additions the notes do not support ("you can use it anytime during your stay"), each in one run out of three. The run before that change scored 84/84. Earlier full runs with 3 runs per case found real failures, which led to the current prompt.
- `evals_memory.py`: 10 short conversations, such as the same "and at Kavos?" after a question about the bus and after one about sunbeds, which need different answers. It also checks that a clear question is not rewritten. Last run: 30/30 (10 cases × 3 runs). In a single run without the memory, 3 of the 7 follow-ups failed; the model got the other 4 right from the notes alone.
- `evals_food.py`: 19 food questions through the real menu server: a general question, nearby on foot, a named restaurant, a price per kilo, a wrong price from the guest, a dish that no restaurant has, a restaurant without a menu, a dish missing from a partial menu, and questions that must not trigger the search. Last full run: 53/54, before the partial menu case was added (18 cases × 3 runs). The failure was a question about a restaurant without a menu, where one draft did not mention it. A prompt rule was added for it, and only that case and one related case were run again (6/6). After the change for general questions, only the five cases it touches were run (1, 2, 3, 14 and 16): case 3 failed because the draft asked about a car the guest had said they do not have, and after a fix cases 3 and 16 passed (6/6). After the partial menu rule, only that case and cases 4 and 8 were run with the final wording (9/9). The menus are not in the repo, so the cases need the same menus to pass.
- The RAG and memory evals above have not been run again since the food rules were added to the prompt.
- `evals_translation.py`: checks the language code, that numbers and times survive the round trip, and that Greek is left as is. The last run scored 27/27 (9 cases × 3 runs).
- `evals_models.py`: the same cases and judge with another model behind the replies. It was used to move the replies from `gemini-3.6-flash` to the cheaper `mistral-5-flash`. All the scores above are from Gemini. Mistral, one run per case: 27/28 RAG, 10/10 memory, 9/9 translation. Food was 15/19: two of the four failures came from area names the search did not recognize ("lagkada", "βολισσο"). The model now gets the list of areas, a rule for "close to the house" was made clearer, and cases 3, 4 and 14 then passed. In the fourth (opening hours) the reply was right but the menus were not searched. The full food set has not been run again after these changes. Mistral sometimes puts a Greek accent on the wrong syllable, which the judge does not notice.
- `test_unknown.py`: pytest for the link/price/phone guard.
- Menu photos have no evaluation set yet. They were checked by hand on one Greek menu (26 dishes, names and prices correct) and one blurry menu board (warning shown, unreadable prices left empty), and the Turkish translation has not been checked by a Turkish speaker.

Known gap: the judge has not been calibrated against human labels yet. It was seen passing a reply that mentioned the wrong house's Wi-Fi.

## Tech stack

- **Backend:** Python, FastAPI, LangGraph (interrupt, conditional edges, Postgres checkpointer), LangChain
- **Models:** `mistral-5-flash` through OpenRouter for drafts, the menu search and translation (set with `REPLY_MODEL`; without it, `gemini-3.6-flash`). Gemini for menu photos and the eval judge (`gemini-3.8-flash`) and for retrieval (`gemini-embedding-2`)
- **Database:** PostgreSQL 17 with pgvector, in Docker
- **Restaurant menus:** MCP server over streamable HTTP (`mcp` Python SDK), in its own container
- **Channels:** Telegram Bot API over plain `requests` (no bot framework)
- **Local web page:** Next.js 15 (`web/`): a test form and an approval page

## Project structure

```
main.py            FastAPI: POST /message (limits, junk filter, idempotent insert), POST /decision, GET /messages
worker.py          claims messages, runs and resumes the graph
graph.py           LangGraph: retrieval, draft, guard, translation, approval interrupt, send
reply_model.py     the model for drafts, menu search and translation, chosen in `.env`
history.py         recent chat of a Telegram guest, and rewriting a follow-up for the search
retrieval.py       pgvector search filtered by property
menus.py           MCP client for the restaurant menu server
translation.py     translation for the host and of host edits
guards.py          deterministic check for links, prices and phone numbers not in the notes or menus
ingest.py          splits data/house-*.md by section, embeds, stores in `chunks`
photo_worker.py    claims menu photos, sends the dishes to the guest and the host, and approved dishes to the menu server
menu_photo.py      reads one photo: is it a menu, and which dishes
guest_bot.py       Telegram bot for guests: /start deep link per house, questions, photos, reply delivery
host_bot.py        Telegram bot for the host: notifications, approve/handoff buttons, edit by reply
host_menu.py       the host's buttons for approving photo dishes: area, restaurant, kind of food
errors.py          saves unexpected crashes to the `errors` table
crash.py           crash points for the recovery tests
db/                schema.sql and numbered migrations
data/              fictional house notes
web/               Next.js test form and approval page (localhost only)
evals_*.py         evaluation runners and cases
```

## Running locally

Requires Docker, a Gemini API key, an OpenRouter API key (only for `REPLY_MODEL`) and two Telegram bots made with @BotFather.

1. Create `.env` in the project root (not committed):

```
GEMINI_API_KEY=...
OPENROUTER_API_KEY=...        # only for an openrouter: model
REPLY_MODEL=openrouter:mistralai/mistral-5-flash   # leave out to use Gemini
TELEGRAM_HOST_BOT_TOKEN=...
TELEGRAM_HOST_CHAT_ID=...     # only this chat can approve
TELEGRAM_GUEST_BOT_TOKEN=...
DB_URL=postgresql://airbnb:airbnb@127.0.0.1:5432/airbnb
```

2. Get the menu server. Clone it next to this repo, or set `MENU_REPO_PATH` in `.env` to where it is:

```bash
git clone https://github.com/tsouk88/restaurant-rag ../restaurant-rag
```

Its menus are not in the repo, so load at least one first (see its README). Do this before step 4: both projects use ports 8000 and 3000. Without menus everything else works, and food questions get "I will send you the details".

3. First time only: create the tables and embed the house notes (bash; on Windows use Git Bash).

```bash
docker compose up -d --wait postgres
for f in db/schema.sql db/0*.sql; do
  docker compose exec -T postgres psql -U airbnb -d airbnb < "$f"
done
docker compose build
docker compose run --rm worker python ingest.py    # embeds data/house-*.md
```

4. Start everything: Postgres, API, menu server, both workers, both bots and the web page.

```bash
docker compose up -d --build
```

The web form is on http://127.0.0.1:3000 and the approval page on http://127.0.0.1:3000/approve.

For development, each Python process can also run from a virtual environment (`uvicorn main:app --reload`, `python worker.py`, `python photo_worker.py`, `python host_bot.py`, `python guest_bot.py`). Stop its container first: Telegram allows only one process per bot to poll for messages.

Guests start with `https://t.me/<guest_bot>?start=house-1`, which is the link inside the QR code for that house.

The database password in `docker-compose.yml` is a throwaway for local use, and all published ports are bound to localhost.

## Status and next steps

The full loop works end to end on Telegram: guest question → draft → host approval or edit → reply delivered in the guest's language. It runs on one PC. The two houses in `data/` are fictional, and the system is not yet used by a real host.

Next:
- calibrate the judge against human labels;
- count wrong off-topic marks on real messages; if they are rare, decline off-topic requests without approval and notify the host;
- classify messages, then run auto-send in shadow mode for categories fully answered by the notes (exceptions, money, complaints and emergencies always go to the host);
- beaches with the wind of the day, and on-duty pharmacies.

## License

All rights reserved. The code is public so it can be read; it is not licensed for reuse.
