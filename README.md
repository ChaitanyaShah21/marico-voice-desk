# Marico General Trade Voice Desk

A local outbound telecalling simulation for the Marico build challenge. The agent identifies a synthetic retailer, checks their mapped distributor’s stock, recommends eligible products, captures and revises a basket, and writes a structured order after an explicit confirmation. The desk also shows callbacks, complaints, human follow-ups and contact suppression.

## Run

Use Python 3.11 or later. Run the commands from the project directory containing the supplied Excel workbook.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python app.py
```

Open **http://127.0.0.1:8000**. The app only listens on localhost. It selects **Sarvam voice** when a key is configured. Without voice configuration, **Transcript rehearsal** runs the complete call, scheduling and order workflow with typed retailer turns.

### Sarvam live demo

Copy `.env.example` to `.env` next to `app.py` and set `SARVAM_API_KEY`. Git ignores this file. Start the app with base dependencies only, without `--local-models`.

```sh
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python app.py --db instance/sarvam-rehearsal.sqlite3
```

Place a **Sarvam voice** call, allow microphone access and say “hello” when you hear the ring. A recognized greeting picks up the simulated call. The default speaker setting pauses microphone input while the assistant speaks and resumes it automatically. With headphones, check **Allow interruptions with headphones** to speak over a reply. The desk waits for recognized words that differ from the assistant’s audio before interrupting. **Record one turn** and **Type a fallback reply** are available after connecting. Use **End call**, then **Rehearse again** to repeat an ended practice call immediately. **Rehearse again** is also available when you select that retailer in the queue.

Sarvam waits for about 1.45 seconds of silence. The desk joins nearby transcripts and varies its additional wait by the wording and call phase. A short verification or permission answer waits 140 ms, a regular turn 350 ms, and a phrase ending mid-thought can wait 650 ms. A standalone invitation like “बोलिए” can advance the opening after identity is verified. Short answers that depend on the previous prompt require it to finish. If you interrupt a read-back, let the repeated summary finish before confirming. Use headphones to reduce speaker echo.

Open **Call timings** for microphone setup, pickup to first audio, and per-turn latency and interruption counts. The downloadable JSON includes the measured stages for the current browser call. Speech-end estimates use Sarvam’s audio timestamps mapped to the browser’s capture clock. Playback start uses the browser event and can differ from the time sound reaches the listener.

The server proxies microphone audio to [Saaras realtime recognition](https://docs.sarvam.ai/api-reference/speech-to-text/transcribe/realtime/ws) and streams ordinary replies from [Bulbul HTTP streaming](https://docs.sarvam.ai/api-reference/text-to-speech/convert-stream). Confirmation read-backs are fully downloaded before playback so a partial stream cannot unlock an order. The same Sarvam key supports [structured language-model interpretation](https://docs.sarvam.ai/api-reference/chat/chat-completions-v2) for unfamiliar replies to completed opening questions and unresolved catalogue questions. The server validates the suggested intent and its supporting words. Replies use localized prompts populated from the current call and workbook. The desk rephrases unclear opening questions and closes politely after three unclear attempts at a question the retailer heard.

### Conversation behavior

The agent speaks politely and ends every reply with one clear question, so the retailer always knows what is needed next. It answers questions at any point in the order, then returns to the open question:

- **Catalogue:** “Saffola Gold available है?” lists each pack with its distributor stock. “Nihar का rate बताओ” lists each pack’s billing price. “Livon क्या है?” describes the product family and its packs. “और कौन से oils हैं?” lists stocked oils not already ordered. Questions about other companies’ products are declined politely.
- **Ranges and demand:** “kya kya samaan available hai?” names each range (coconut oil, cooking oil, foods, personal care) with its stocked products. “foods mein kya kya hai?”, “personal care ke kaun se products hain?” and “hair care mein kya milega?” list that range. “kaun se products ki demand zyada hai?” names the in-stock products with the highest monthly purchase value among shops on the same distributor, from the workbook’s purchase history.
- **Offers and schemes:** the workbook has no scheme data, so “discount hai kya?”, “koi scheme chal rahi hai?” and “any offers?” get an honest answer that quotes the billing price and offers a sales representative.
- **Language:** an English sentence gets an English reply and Hindi or Hinglish gets Hindi, whatever the retailer’s stated preference.
- **Order state:** “total कितना हुआ?”, “मेरे order में क्या है?” and “add किया है क्या?” are answered from the draft. A pending add-on offer is repeated afterwards, so “ठीक है 2 दे दो” applies to the offered item rather than the previous line.
- **Who is calling:** “आप कौन बोल रहे हो?” is answered in the opening and during the order.
- **No loops:** an unclear reply re-asks the open question once, then asks for just the number or one short sentence. Next it offers a representative. After five misses, a representative is booked to finish the order. The agent does not repeat the same line.
- **Natural counts:** after “how many?”, filler around the number is ignored, as in “25 piece कर दो आप” or “अरे 25 बोला ना”. A negation, a past purchase or an unknown product keeps the count out of the order.
- **No silent loss:** a bare “नहीं” mid-order answers the last question (skip that line, or hold the read-back). It never ends the call or clears the basket. Only a “no” with nothing in progress ends the call.
- **Several items at once:** clear lines are added. An item needing a pack or stock decision is asked about, with its quantity remembered. Remaining lines follow, whether they were joined by “और” or separated by commas. A correction naming a product already in the order changes that line.
- **Packs that do not exist:** “Saffola Gold 500 ml” gets “500 ml में नहीं आता, 1 लीटर या 5 लीटर में आता है”, and the stated quantity is kept for the chosen pack. With one real pack the agent offers it directly. A size without a brand, as in “…200 ml की 50, 500 ml की 10”, uses the product named just before.
- **Questions inside an order:** “Aloe Vera 15 piece. कौन सा दूसरा Advance होगा?” adds the line and answers the question. “मैंने कुछ पूछा था” is answered or prompts the retailer to repeat it.
- **Self-corrections:** in “2 से कुछ नहीं होगा, 10 piece कर दो” or “25 कर दो, 50 ज़्यादा बोल दिया”, the instructed number is used. A plain list of numbers still gets a “which number?” question.
- **Natural confirmation:** after a heard read-back, these place the order: “जी”, “हाँ order लगा दो”, “बिल्कुल लगा दीजिए”, “yes, go ahead”, and longer sentences such as “मैंने कहा जी order लगा दीजिए”. A soft “ok” or an unclear reply gets a short “क्या ऑर्डर लगा दूँ? हाँ या नहीं” question instead of the full summary again. Negated or conditional wording never confirms, for example “मत लगाओ”, “रुको”, “बाद में” or “अगर …”.

Rules handle common replies instantly. When they cannot place a reply, Sarvam’s language model reads it **together with the agent’s last question** and knows that speech recognition mishears short Hindi words. “Ji” after “do you handle orders?” is yes. “Muche” after “whom should I speak to?” is मुझसे (me). “uske 25 rakh lena bhaiya” after “how many?” is 25. Each model label must cite words the retailer actually said, and a count must appear in the reply. The model can answer questions, verify the contact and supply a count for the product under discussion. It cannot pick a product, remove a line or confirm an order. Before giving up on a noisy opening, the agent asks one plain yes-or-no question.

### Interface

The desk uses the [IBM Carbon Design System](https://carbondesignsystem.com/) g10 theme: its published [colour tokens](https://carbondesignsystem.com/elements/color/tokens/), productive [type scale](https://carbondesignsystem.com/elements/typography/type-sets/), UI shell, tags, progress indicator, data table and inline notifications. Text is set in IBM Plex Sans, Plex Sans Devanagari and Plex Mono. The fonts are bundled in `marico/static/fonts` under the SIL Open Font License, so the page makes no external requests. The call header shows a five-step progress indicator from contact verification to outcome.

## Three-minute demo

1. Select **End-to-end order** in the **Rehearsal library**. The simulation clock is November 20, 2026, at 15:30 India Standard Time. Place the call to **R003 Friends Provisions** and answer as the retailer.
2. Say **“Haan ji”** to verify the contact and again when asked if it is a good time. Then say **“Parachute 500 ml ka stock kam hai.”** The recommendation should cite the six pieces from the retailer’s history.
3. Say **“Parachute 500 ml ke ek darjan de dijiye.”** Accept the two-pack Livon 50 ml trial with **“Haan ji.”**
4. Switch to English and say **“Actually, make the Parachute 500 ml 15 pieces.”** The revised basket is 15 Parachute 500 ml and two Livon 50 ml at **₹2,808**. Listen to the full summary, or mark it read in transcript mode, and say **“Yes, place the order.”**
5. Download the order JSON. For spontaneous cases, the library gives starting retailers for an unavailable pack, a complaint, box-to-piece clarification, callback, Tamil and do-not-call suppression.

In the local speech rehearsal the Hindi pack-size phrase needed clarification. Repeating “Please send a dozen Parachute five hundred millilitre bottles” recovered the order and exercised the language switch. Start with a short turn and state the full product and pack if the agent asks.

Use a **new database path** for an independent demo or a different workbook. A completed call affects scheduling cooldown, the distributor balance and any follow-ups in its database. A database records its workbook fingerprint so a later import cannot silently combine different catalogue and stock snapshots.

```sh
.venv/bin/python app.py --db instance/rehearsal-2.sqlite3
```

## Architecture

The agent treats shelf-stock statements and questions about quantity or margin as information. To change the basket, it needs an order instruction or a quantity in response to a specific question. A request such as “Send ten if you can deliver tomorrow” pauses checkout. The retailer can ask for a human follow-up or explicitly withdraw the condition and restate the order. A stated rupee cap remains in effect for the call and applies to the full draft at distributor billing prices. The desk shows the cap and any unresolved condition next to the basket.

“Same quantity as last time for Parachute 500 ml” produces a proposal for that exact pack, subject to stock and retailer agreement. The workbook has purchase history by product, so reconstructing a previous multi-product order requires information beyond the workbook. The agent can queue follow-up for delivery, credit, margin and product label questions when it lacks the source data to answer.

| Component | Responsibility |
|---|---|
| `catalogue.py` | Workbook parsing, cross-sheet integrity, exact product facts, purchase history and stock-aware candidate ranking |
| `interpret.py`, `speech.py`, `local_voice.py` | Locale and intent interpretation, quantities, speech adapters and validation of quoted model fields |
| `dialogue.py`, `prompts.py` | Call state, bounded recommendations, turn-by-turn clarification, localized read-backs and action rules |
| `store.py`, `service.py` | Eligibility, recorded outcomes, transactional order and stock write, idempotent turns and receipt export |
| `templates/` and `static/` | Queue, retailer answering controls, recording and playback, transcript and receipt view |

This is a modular monolith. Flask validates and routes requests. The campaign service runs speech or interpretation outside the database write transaction, then checks the call version before applying the turn. Dialogue rules own basket edits and require a new read-back after changes. SQLite commits stock deductions and the receipt together. Retried turns reuse the same request ID and return the latest state. The browser is the trusted operator console and reports when its playback completes.

The workbook’s inventory is imported as opening stock. Calling windows use the simulated clock. For review, the receipt includes a real capture timestamp and indicates that it was captured in the simulator. All phone identifiers are synthetic and the distributor integration is represented by a persisted JSON receipt. The console accepts loopback hosts and same-origin browser requests. A shared deployment would require authentication, role-based access and a consent audit tied to its telephony channel.

## Verify

```sh
.venv/bin/python -m unittest discover -s tests -v
node --check marico/static/desk.js
```

The API tests cover the 19 workbook cases and additional order, scheduling and provider failure behavior. The browser integration test requires Chromium and Node 20 or later. Set `CHROMIUM` to the browser binary if needed.

```sh
PYTHON=.venv/bin/python CHROMIUM=chromium node tests/browser_smoke.mjs
```

The optional offline adapter is available for local evaluation. Its audio verification script writes recognized utterances, outcomes and backend timings to a JSON report.

```sh
.venv/bin/python -m pip install -r requirements-local.txt
.venv/bin/python scripts/download_voice_models.py
.venv/bin/python scripts/verify_local_voice.py
```

The [solution presentation](submission/Marico_Solution_Presentation.pdf) covers the architecture, technology stack and integrations, and the [scalability approach](submission/Marico_Scalability_Approach.pdf) covers the route from pilot to 5 lakh retailers. See the [case study](CASE_STUDY.md) for the sales rules and production plan, and the [evaluation](submission/Evaluation.md) for test results and limitations. The [sample order](submission/sample-order.json) shows the distributor-facing receipt and the [browser capture](submission/sarvam-voice-desk.png) shows the completed Sarvam rehearsal.
