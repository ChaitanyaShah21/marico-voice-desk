# Marico General Trade Voice Desk

A local outbound telecalling simulation for the Marico build challenge. The agent identifies a synthetic retailer, checks their mapped distributor’s stock, recommends eligible products, captures and revises a basket, and writes a structured order after an explicit confirmation. The desk also shows callbacks, complaints, human follow-ups and contact suppression.

## Run

Use Python 3.11 or later. Run the commands from the project directory containing the supplied Excel workbook.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python app.py
```

Open **http://127.0.0.1:8000**. The app only listens on localhost. Default mode is **Transcript rehearsal**, which runs the complete call, scheduling and order workflow using typed retailer turns.

### Voice modes

| Mode | Setup | What it uses |
|---|---|---|
| **Local voice** | Install the optional dependencies and download weights once using the commands below. | Faster Whisper small for speech recognition, Piper for English/Hindi/Tamil speech, local dialogue rules. Audio inference runs on the machine. |
| **Sarvam voice** | Set `SARVAM_API_KEY` in the server environment and run `app.py`. The key is used only on the server. | Saaras v4 speech recognition, Bulbul v4 Flash speech synthesis and an optional model call for unresolved catalogue questions. Known turns go straight to the rules. |
| **Browser voice** | Select it in a browser with working speech recognition and a voice for the selected language. | Browser speech input and playback with the local dialogue rules. Availability and network use depend on the browser. |

```sh
.venv/bin/python -m pip install -r requirements-local.txt
.venv/bin/python scripts/download_voice_models.py
.venv/bin/python app.py --local-models instance/models
```

The local model download is roughly 650–700 MB. The first turn may take longer while the models load. Use Chrome or Chromium at localhost and allow microphone access. Click **Start microphone**, speak one short turn, then **Stop and send**. In browser mode, set the microphone language if the recognition service needs it. In server voice modes, the agent starts playback automatically when the browser allows it. **Replay assistant** can repeat the latest response. A voice read-back becomes eligible for confirmation after playback completes. Transcript rehearsal has a manual **Mark read-back as read** control.

The download script saves the upstream Piper model cards alongside the weights. The local voices are evaluation assets. Review their terms before a commercial rollout. On Windows, use the virtual environment's `.venv\Scripts\python.exe` in place of `.venv/bin/python`.

## Three-minute demo

1. Select **End-to-end order** in the **Rehearsal library**. The simulation clock is November 20, 2026, at 15:30 India Standard Time. Place the call to **R003 Friends Provisions** and answer as the retailer.
2. Say **“Haan ji”** to verify the contact and again when asked if it is a good time. Then say **“Parachute 500 ml ka stock kam hai.”** The recommendation should cite the six pieces from the retailer’s history.
3. Say **“Parachute 500 ml ke ek darjan de dijiye.”** Accept the two-pack Livon 50 ml trial with **“Haan ji.”**
4. Switch to English and say **“Actually, make the Parachute 500 ml 15 pieces.”** The revised basket is 15 Parachute 500 ml and two Livon 50 ml at **₹2,808**. Listen to the full summary, or mark it read in transcript mode, and say **“Yes, place the order.”**
5. Download the order JSON. For spontaneous cases, the library gives starting retailers for an unavailable pack, a complaint, box-to-piece clarification, callback, Tamil and do-not-call suppression.

In the local speech rehearsal the Hindi pack-size phrase needed clarification. Repeating “Please send a dozen Parachute five hundred millilitre bottles” recovered the order and exercised the language switch. Start with a short turn and state the full product and pack if the agent asks.

Use a **new database path** for an independent demo or a different workbook. A completed call affects scheduling cooldown, the distributor balance and any follow-ups in its database. A database records its workbook fingerprint so a later import cannot silently combine different catalogue and stock snapshots.

```sh
.venv/bin/python app.py --local-models instance/models --db instance/rehearsal-2.sqlite3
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

After downloading the local weights, the audio verification script replays generated retailer speech through the real recognition, order and playback stack. It writes the recognized utterances, outcomes and backend timings to a JSON report.

```sh
.venv/bin/python scripts/verify_local_voice.py
```

See the [case study](CASE_STUDY.md) for the sales rules and production plan, and the [evaluation](submission/Evaluation.md) for test results and limitations. The [sample order](submission/sample-order.json) shows the distributor-facing receipt and the [browser capture](submission/local-voice-desk.png) shows the completed voice rehearsal.
