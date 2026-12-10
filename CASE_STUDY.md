# AI-powered General Trade telecalling

**Marico candidate build challenge · Prototype and rollout case**

## Product

The Voice Desk simulates an outbound replenishment call with a synthetic retailer. It uses the retailer’s purchase history and preferred language, checks their distributor’s stock, and captures a confirmed order in a format a distributor can consume. The same flow records an agreed callback, an opt-out or a human follow-up as separate outcomes.

| Demo interaction | Observable result |
|---|---|
| R003 Friends Provisions switches from Hindi to English and changes the 500 ml Parachute quantity from 12 to 15 | The change replaces the previous quantity. Two Livon 50 ml trial packs can be added as a separate line. |
| The assistant reads back the revised basket and the retailer gives a clear confirmation | The simulated distributor receives a structured receipt for **₹2,808**, calculated as 15 × ₹176 + 2 × ₹84 at distributor billing prices. |
| A retailer asks for two boxes or an unavailable pack | The agent asks for total sellable units or offers a relevant in-stock pack with its own price. A different pack needs the retailer’s agreement. |

The supplied workbook contains 100 retailers, 20 SKUs, 1,000 retailer/SKU history rows, and 200 stock records across 10 distributors. Its 19 scenario rows were loaded as supplied. R001 Sharma Traders, used in the brief’s example, is suppressed by its do-not-call flag. The primary demo uses R003.

## Technology and reliability

```mermaid
flowchart LR
    A[Retailer eligibility and calling window] --> B[Outbound call simulator]
    B --> C[Speech recognition]
    C --> D[Turn interpretation]
    D --> E[Call and order state]
    F[(Workbook and SQLite)] <--> E
    E --> G[Synthesized reply]
    G --> B
    E --> H[Confirmed JSON receipt]
```

With Sarvam configured, the browser keeps a server-owned Saaras speech stream open. In the default speaker setting it sends silence while Bulbul speaks and briefly after playback to filter speaker echo. With headphones, interruption waits for recognized words distinct from the current reply. Final transcripts drive the dialogue, and critical read-backs are buffered before playback so a cut-off stream cannot unlock confirmation. The desk also supports recorded-turn Sarvam and typed rehearsal. The application owns prices, inventory, business rules and order commits in every mode.

Live speech allows a brief mid-sentence pause and combines adjacent transcript fragments. A turn carries the last prompt that finished playing before the retailer began speaking. This keeps a continuation from being taken as an answer to an unheard question. When the voice agent misses a request, it first asks the retailer to restate it. The retailer can always ask for a representative directly.

In the browser simulation, a spoken greeting picks up the ringing call and the microphone stays on throughout. A carrier integration would open recognition on the carrier’s answer event. The production estimates model that connected duration.

An order is a draft until the current basket revision has been read back and the retailer gives a clear affirmative response to the placement question. A quantity or SKU correction invalidates the previous read-back. SQLite serializes writes. The transaction checks current stock and writes the receipt together with its stock deductions. Turn IDs prevent duplicate writes on retry and return the latest state. Session versions reject stale requests. The export includes retailer and distributor IDs, item SKU, pack and selling unit, quantity, price, line value, currency, order value and confirmation status.

## Business rules

| Decision | Prototype rule |
|---|---|
| **When to call** | Use the preferred local window, purchase cadence, recent contact and opt-out status. Prioritize agreed callbacks and overdue stocked items. Limit unanswered retries and hold retailers with a queued human escalation. |
| **What to recommend** | Ask about shelf stock. Resolve the product requested first. For a general suggestion, rank stocked purchase history by age and use preferred brand to break ties. |
| **How much** | Start from the last purchased quantity capped at distributor stock. The retailer can give a different valid quantity. Convert a dozen to 12, ask for total units when case size is missing, and distinguish pack volume from pack count. |
| **What counts as a request** | Treat a shelf count or a question about quantity or margin as information. For a named pack, offer its last purchased quantity as a proposal. The workbook records product-level history. |
| **When to cross-sell or upsell** | Offer at most one relevant candidate after the first basket item. The workbook’s opportunity hint can inform a small first-time assortment trial or a known item due for replenishment. Skip the automatic add-on when a retailer sets a spending cap. Show a larger same-product pack on request when stock allows. |
| **Which terms can be honoured** | Apply a retailer’s rupee cap to the whole draft at distributor billing prices. Pause checkout for a delivery or credit condition that needs validation. Offer a human follow-up or ask the retailer to restate the order after explicitly withdrawing the condition. |
| **When to escalate** | Record a human task for complaints, an explicit request or accepted referral for unresolved questions. Record time-specific callbacks only after the retailer supplies a suitable time. Honour opt-outs immediately. |

## Business impact and pilot

Compare the pilot with human telecalling across matched or randomized retailer groups by language, distributor and baseline spend. Use the same opportunity window for both. Track unique retailers reached and callbacks kept, contacts per staffed hour, accepted orders per eligible attempt and per answered call, average accepted order value, new-to-outlet SKUs fulfilled, and fully loaded cost per accepted order. Follow through to cancellation, fulfilment, complaints, correction, opt-out and escalation workload. A larger order is valuable when the distributor can fulfil it and the retailer can sell through the assortment.

**Illustrative costs.** In the turn-based scenario, 0.9 minutes of speech input, 1,000 spoken characters, and 10,000 input plus 1,000 output language-model tokens cost about ₹2.57 per answered call at the rates used for planning. Add an illustrative ₹2.50 for 2.5 minutes of connected telephony and ₹0.50 blended overhead per attempt. At a 50% answer rate and 20% accepted conversion after answer, this is approximately ₹30 per accepted order. At 10% connected conversion it is approximately ₹61. For continuous recognition, use the provider-reported audio duration, which includes time when the microphone is open. A pilot must replace these assumptions and measure incremental fulfilled contribution. [Provider prices and limits](https://docs.sarvam.ai/api/getting-started/pricing)

## Roadmap to 500,000 outlets called daily

Interpret the target as **500,000 distinct outlets attempted**. The model assumes 1.2 attempts per outlet, 50% answer rate, 30 seconds of ring/connect occupancy per attempt, then 2.5 minutes per answered call. The four supplied two-hour windows give eight callable hours. The busiest workbook window contains 39 of 97 unrestricted outlets. Use a 40% peak share until pilot traffic gives a representative curve.

| Capacity | Planning estimate |
|---|---|
| Attempts | 600,000 daily, averaging 1,250 starts/minute over eight hours |
| Busy two-hour window | 240,000 attempts, or 2,000 starts/minute before headroom |
| Channels | 2,000 × (0.5 + 50% × 2.5) = 3,500 occupied at peak. Reserve about **4,400 channels** and **42 starts/second** with 25% headroom. |
| Speech and model | At eight turns per answered call, approximately **8,000 requests/minute** for synthesis and for turn-based speech recognition before retries. Continuous recognition instead needs about **2,500 concurrent streams** at 1,000 answers/minute × 2.5 minutes, before headroom. The prototype calls the model for unresolved catalogue questions, so model demand depends on that share. |

Start with a consented 500–1,000-outlet pilot across two distributor clusters. Expand through 10,000 and 50,000 outlets per day after proving accuracy, cost per accepted order, human follow-up capacity and distributor fulfilment. Add telephony and streaming audio, a queue partitioned by market and distributor, per-language quality gates, independent quotas for call starts and speech stages, a shared transactional database, and a durable distributor delivery queue. Track distributor acceptance separately from order capture and pause call starts when the affected distributor or speech provider is unhealthy. Obtain approval for production calling, consent, suppression, retention and recording practices with Marico and its telecom partner. [TRAI sender guidance](https://www.trai.gov.in/advice-to-senders)

At a hypothetical 1% escalation rate across 300,000 answered calls, 3,000 tasks at five minutes each would take 250 staff hours a day. Model this alongside vendor throughput before each expansion.

The prototype uses a static initial stock snapshot and simulated distributor receipts. It can demonstrate order correctness and exception handling locally. Production conversion, cost, call quality on retailer networks and capacity require measured pilot evidence.
