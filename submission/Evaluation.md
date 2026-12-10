# Prototype evaluation

## Automated evidence

All 113 Flask and adapter tests passed on December 10, 2026. The suite runs against the original workbook and fresh temporary SQLite databases. The tests exercise all **19 supplied workbook scenarios** and targeted regressions, including ambiguous units and quantities, revised read-back, duplicate submission, competing stock commits, verified identity, immediate retry of ended rehearsals, no-answer retries, do-not-call and provider timeout recovery.

The interview-panel review added regressions for negated orders, mixed price questions, ambiguous multi-item edits, unnamed quantity corrections, refusals of substitutions and callbacks, and questions that sound like confirmation. It also checks stale-response recovery, a single attempt per callback appointment, separation of workbook snapshots, same-origin browser access, and confinement of model assistance to opening replies and catalogue questions.

The business policy regressions verify that stock statements and margin questions leave the draft unchanged, delivery conditions persist across later turns, a referral keeps the original condition, and lowering a cap invalidates the old read-back. They cover a ₹700 cap blocking a ₹880 draft until the retailer reduces it to ₹528, ambiguous budget wording, acceptance of one named historical quantity, and a delivery complaint followed by contact suppression that preserves the already confirmed order. These cases use transcript input.

The Chromium transcript rehearsal used the real interface and API and recovered from an injected lost turn response without repeating the turn. It showed a pending delivery condition and its explicit withdrawal. After an English quantity correction, it displayed a spending limit below the draft total and blocked the read-back until the cap was revised. The correct read-back and confirmation produced the ₹2,808 receipt in `sample-order.json`. The browser returned no uncaught JavaScript errors. The workspace fit desktop, tablet and phone viewports down to 320 pixels. Escape dismissed the rehearsal dialog and restored focus. Returning to the queue focused the selected retailer.

## Sarvam voice evidence

The credentialed test received real Saaras speech-start, partial, speech-end and final events. Bulbul returned streamed MP3 audio. The [browser rehearsal](sarvam-voice-desk.png) sent a generated Hindi microphone fixture through live recognition, used typed fallback for later retailer turns, and captured the ₹2,808 order. An injected speech-start event interrupted the read-back and blocked confirmation until a fresh summary finished. The separate adapter tests check HTTP failure and retry behavior with simulated responses. Physical microphones, retailer accents and real telephone networks remain pilot checks.

With the revised turn timing, live Saaras treated a generated Hindi identity sentence containing an inserted 850 ms pause as one utterance. A browser regression injected two fragments of the identity reply and verified that they reached the server together. The reported “मैं Marico Set Wet का order संभालता हूँ” continuation kept the basket and follow-up queue empty. An ordinary Hindi stock question took 2.90 seconds with the previous voice setup and 2.48 seconds with the revised setup in a single comparison using the same text. Read-backs use a separate, steadier pace.

In a December 10 Chromium rehearsal, a generated “नमस्ते” picked up the ringing call on an interim transcript. The same microphone remained open for the identity reply. In this single run, microphone setup took 332 ms and pickup detection to the start of greeting playback took 1,096 ms. The short permission reply went from final transcript to API submission in 142 ms with the 140 ms grace. Ordinary turns in the same run took 351–356 ms at that stage. The dialogue round trip was 83–100 ms across five turns. Playback started after 637 ms for one streamed ordinary reply and 2,786 ms for one buffered read-back. Some regression turns and the read-back interruption were injected. These numbers describe the test environment and the browser playback event. [Browser timing export](duplex-latency.json)

A second Chromium rehearsal verified a generated Hindi and English identity sentence about handling Friends Provisions’ orders. An injected “हां हां बोलिए” advanced to the stock conversation before the permission prompt finished. Final transcript to submission took 142 ms for that turn and the dialogue request took 96 ms. A separate live test of eight synthetic text replies checked unfamiliar wording for identity and permission, including statements that merely acknowledged hearing the agent. All eight matched the expected action in one run. Median interpretation time was 333 ms, with a range of 296–390 ms, including the provider request. These timings exclude speech recognition and playback.

The speaker protection regression injected a spurious speech event and transcript during greeting playback. The browser kept playing the greeting and recorded no retailer turn. In headset mode, it ignored a transcript matching its own read-back, interrupted when distinct words arrived, and required a complete fresh read-back before confirmation. The transcript browser rehearsal also ended a call and started a fresh one with **Rehearse again**. These browser tests use generated audio and injected speech events. They do not measure the acoustics of a physical speaker and microphone.

The order dialogue regressions replay the Mahalaxmi Kirana Store transcript. The agent keeps regular and Advansed Parachute requests pending across pack clarification. For a selected Jasmine pack, it asks which count to use when the retailer says 50 and 15, then applies “As I said, 15” to that pack. The complete paired order test rejects 30 regular 200 ml bottles at the mapped distributor’s stock of eight and confirms a two-line basket only after read-back.

## Conversation quality regressions

A December 10 review replayed two retailer calls in which the agent repeated a pack question, ignored questions about other products and mixed up quantities. The cause was a pending question that captured every later turn it could not interpret. Thirty-nine conversation regressions in `tests/test_conversation.py` now cover the fixes:

- **Questions get answers.** Questions about stock, price, pack lists, product descriptions, other oils, other companies, running total, draft contents and the caller’s identity are each answered during an open pack choice. The open question then resumes.
- **No loops.** Two unclear replies drop the pending question and offer other help.
- **Add-on offers.** A bare count after an add-on offer applies to the offered item. A correction such as “make that 15” still targets the last line.
- **Basket safety.** “नहीं” in the middle of an order never discards the basket. A “no” after the read-back holds checkout.
- **Counts.** The same count spoken twice for one pack is not treated as a conflict. Imperatives such as “डाल दो” are not read as the number two.
- **Confirmation.** Natural Hindi confirmation places an order after a heard read-back. A soft “ok” does not.
- **Answers to “how many?”.** A count is taken when the rest of the sentence is conversational filler, as in “25 piece कर दो आप”, “अरे 25 बोला ना” or “chalo 25 kar do”. An unknown product word, a negation, a past purchase, a shelf count or “25 ya 30” is not taken. Repeating the count just given confirms that line and does not answer a pending add-on offer. A misheard “set weight” resolves to the Set Wet product under discussion.
- **Multi-item orders and confirmation.** A replayed three-item call previously discarded all three lines because one was ambiguous. Clear lines are now kept, the ambiguous or over-stock line is asked about with its quantity, and queued lines follow. In that call, “जी” and “मैंने कहा जी order लगा दीजिए” after the heard read-back were not recognised. Both now place the order. Negated and conditional wording does not, and low-confidence speech still never confirms.
- **Packs and follow-up questions.** In another replayed call, the retailer asked for 500 ml Saffola, which comes only in 1 and 5 litre packs, and heard “didn’t understand” three times. The agent now names the real packs and keeps the count. A size without a brand uses the previous product. A question asked within an order is answered after the line is added. Family questions list every pack instead of the line just ordered. Product names in Latin script no longer switch the reply to English.
- **Bounded confusion.** The third unclear reply asks for one short sentence and the fourth offers a representative. The fifth records a human follow-up and ends politely. No reply repeats while the agent is confused.
- **Ranges, demand and schemes.** Open-ended “what do you have?” gets a summary by range. Range questions list only that range. Demand questions rank in-stock products by monthly purchase value among shops on the same distributor. Discount, scheme and offer questions are answered honestly, because the workbook holds no scheme data.
- **Opening and callbacks.** Romanised Hindi price, total, product and callback questions are handled, and so are natural identity replies such as “हाँ जी, मैं ही देखता हूँ”.

**Context for the model.** A later rehearsal ended at the opening after “Ji.”, “Ji.” and a misrecognised “Muche” (मुझसे). The model had been shown the retailer’s words without the question they answered. It now receives the agent’s last prompt, guidance about common Hindi misrecognitions, and an evidence requirement. Rules accept a bare “जी” in the opening and self-references such as “मुझसे” or “मैं ही”. The agent asks one plain yes-or-no question before ending a noisy opening. The model can supply a count for the product under discussion only if that number appears in the reply.

In a live check against the Sarvam conversation model, contextual labels were correct for nine opening and quantity replies. They included one natural identity reply, a “go ahead” reply and an informal count. A past purchase and a shelf count were not taken as orders. Model calls took about 0.3–0.7 seconds, with one at 1.6 seconds.

The Friends Provisions transcript replays end to end to a ₹9,000 two-line order. A live run of six romanised Hindi questions against the Sarvam conversation model confirmed that it classified an identity question that the rules missed. It added no order lines.

The interface was restyled using the IBM Carbon g10 tokens and components described in the README. Both the transcript and the Sarvam Chromium rehearsals passed after the restyle at 1440, 1024, 768, 390 and 320 pixel widths.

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
