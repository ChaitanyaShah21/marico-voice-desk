# Prototype evaluation

## Automated evidence

All 56 Flask and adapter tests passed on December 9, 2026. The suite runs against the original workbook and fresh temporary SQLite databases. The tests exercise all **19 supplied workbook scenarios** and targeted regressions, including ambiguous units and quantities, revised read-back, duplicate submission, competing stock commits, verified identity, no-answer retries, do-not-call and provider timeout recovery.

The interview-panel review added regressions for negated orders, mixed price questions, ambiguous multi-item edits, unnamed quantity corrections, refusals of substitutions and callbacks, and questions that sound like confirmation. It also checks stale-response recovery, a single attempt per callback appointment, separation of workbook snapshots, same-origin browser access, and confinement of model assistance to catalogue questions.

The business policy regressions verify that stock statements and margin questions leave the draft unchanged, delivery conditions persist across later turns, a referral keeps the original condition, and lowering a cap invalidates the old read-back. They cover a ₹700 cap blocking a ₹880 draft until the retailer reduces it to ₹528, ambiguous budget wording, acceptance of one named historical quantity, and a delivery complaint followed by contact suppression that preserves the already confirmed order. These cases use transcript input.

The Chromium transcript rehearsal used the real interface and API and recovered from an injected lost turn response without repeating the turn. It showed a pending delivery condition and its explicit withdrawal. After an English quantity correction, it displayed a spending limit below the draft total and blocked the read-back until the cap was revised. The correct read-back and confirmation produced the ₹2,808 receipt in `sample-order.json`. The browser returned no uncaught JavaScript errors. The workspace fit desktop, tablet and phone viewports down to 320 pixels. Escape dismissed the rehearsal dialog and restored focus. Returning to the queue focused the selected retailer.

The Sarvam adapter was exercised with simulated HTTP responses and an injected timeout. This validates application wiring, JSON shape and safe retry behavior. Account access and provider audio quality require a credentialed run.

## Local voice evidence

The local audio test generated retailer WAV fixtures, processed them with real Faster Whisper recognition, ran the call and order rules, and verified Piper’s synthesized replies. [The audio report](voice-evidence.json) contains the intended utterances, recognized text, outcomes and timings.

| Call | Observed behavior |
|---|---|
| Hindi-to-English order | Clarified the pack when the Hindi audio did not resolve it. Continued in English, interpreted a dozen as 12, accepted the Livon trial, replaced 12 with 15, and confirmed ₹2,808. |
| Tamil order | Recognized the store verification and Tamil quantity, read back five Parachute 500 ml pieces, and confirmed ₹880. |
| Out-of-stock SKU | Kept the zero-stock 200 ml pack out of the basket and offered an available 500 ml pack. |
| Boxes versus pieces | Asked for individual units and used the spoken clarification of ten pieces. |
| Previous delivery complaint | Recorded a human follow-up and no order. |
| Refusal and callback | Recorded the callback for 18:15 India Standard Time and no order. |

A separate generated-speech call left a spoken shelf count out of the basket, recognized “seven hundred rupees” as a ₹700 cap, and rejected five ₹176 packs. It then paused a three-pack request conditional on delivery tomorrow and recorded the condition in a human follow-up, with no order captured. [Business speech report](business-voice-evidence.json)

A separate Chromium local-voice smoke test passed with a generated Hindi file as its microphone input. It exercised actual browser microphone capture and upload for identification, typed fallback for later turns, spoken read-back completion, and the ₹2,808 receipt. A longer capture of the same short reply returned “Haji” and the assistant asked again. The passing test used the recognizer’s short, language-hinted capture. Physical microphone quality and retailer accents are separate pilot checks.

On December 9, 2026, the 8-core ARM64 development host processed 26 generated audio turns across the six cases in the table. Median time for backend recognition, dialogue and reply synthesis was 7.0 seconds. The 95th percentile was 18.5 seconds. The run included one model startup, and repeated replies could hit the synthesis cache. Other local tests overlapped with parts of the run. The timings exclude browser playback and telephone network time.

## Order proof

| Retailer | Distributor | Product | Confirmed units | Unit billing | Line value |
|---|---|---|---:|---:|---:|
| R003 | D001 | P001 Parachute Coconut Oil 500 ml | 15 | ₹176 | ₹2,640 |
| R003 | D001 | P013 Livon Serum 50 ml | 2 | ₹84 | ₹168 |
| | | **Total** | | | **₹2,808** |

The API checks D001’s simulated remaining stock of 119 and 47 for these items, and one committed order after confirmation.

## Production assumptions

Real telephone quality, peak concurrency, model service contracts, live distributor inventory and commercial lift require a consented pilot. The cost and capacity figures in the case study are planning estimates.
