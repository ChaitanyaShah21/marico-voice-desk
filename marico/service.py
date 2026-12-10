"""Application entry points for calls, speech turns and order receipts."""

from datetime import datetime, time
import hashlib
import json
from uuid import uuid4

from .catalogue import IST, rupees
from .dialogue import Dialogue, new_state
from .interpret import LOCALES, PACK_OPTIONS, PRICE, STOCK_QUESTION, any_phrase, contains, normalize, rule_turn
from .speech import ProviderError
from .store import Conflict


class Missing(Exception):
    """The requested simulated call or record does not exist."""


def can_interrupt(turn, utterance, state):
    """Allow self-contained requests while a previous prompt is still unheard."""
    if turn.intent in {"opt_out", "wrong_contact", "complaint", "callback", "human", "cancel", "hold_order",
                       "identity_question"}:
        return True
    if turn.intent == "identity":
        return state["verified"] or contains(normalize(utterance), state["contact_store"])
    if turn.intent == "permission_granted":
        return state["verified"] and state["phase"] == "permission" and not state["needs_language"] and not state["pending"]
    if state["phase"] != "shop":
        return False
    if turn.intent == "continue":
        return not (state["summary"] or state["offer"] or state["pending"])
    if turn.intent in {"paired_order", "paired_quantity", "paired_choice", "browse", "basket_question", "skip_offer",
                       "total_question", "product_question", "demand"}:
        return True
    if turn.intent in {"quote", "discover"} and any_phrase(normalize(utterance), PRICE + PACK_OPTIONS + STOCK_QUESTION):
        return True
    if turn.intent in {"budget", "conditional_order", "summary", "language"}:
        return True
    if turn.intent != "edit" or not turn.edits:
        return False
    if all(edit.product and edit.quantity for edit in turn.edits):
        return True
    # The retailer already identified this pack in their own words, so the quantity has a clear referent.
    pending = state["pending"] or {}
    return (len(turn.edits) == 1 and bool(pending.get("retailer_named_pack"))
            and turn.edits[0].unit == "pack" and bool(turn.edits[0].quantity))


class Campaign:
    def __init__(self, catalogue, store, voices):
        self.catalogue = catalogue
        self.store = store
        self.voices = voices
        self.default_time = datetime.combine(catalogue.snapshot, time(15, 30), IST)

    def clock(self, value):
        if not value:
            return self.default_time
        if not isinstance(value, str) or len(value) > 32:
            raise ValueError("Use a date and time in the simulated calling clock.")
        try:
            result = datetime.fromisoformat(value)
        except ValueError as exc:
            raise ValueError("Use a date and time in the simulated calling clock.") from exc
        result = result.astimezone(IST) if result.tzinfo else result.replace(tzinfo=IST)
        if result.date() < self.catalogue.snapshot:
            raise ValueError("The simulated clock must start on or after the workbook snapshot.")
        return result.replace(microsecond=0)

    def retailers(self, now):
        queue = []
        with self.store.connection() as db:
            for retailer in self.catalogue.retailers.values():
                eligible, reason, priority = self.store.eligibility(db, retailer, now)
                entry = {
                    "id": retailer.id, "contact_id": retailer.contact, "name": retailer.name,
                    "city": retailer.city, "distributor_id": retailer.distributor,
                    "language": retailer.language, "window": retailer.window_label,
                    "eligible": eligible, "reason": reason, "priority": round(priority, 2),
                }
                if reason == "Recent contact":
                    recent = self.store.latest_retailer_call(db, retailer)
                    if recent and recent["status"] == "hangup":
                        retry_id = recent["id"]
                        if self.store.eligibility(db, retailer, now, retry_of=retry_id)[0]:
                            entry["retry_call_id"] = retry_id
                queue.append(entry)
        return sorted(queue, key=lambda item: (not item["eligible"], -item["priority"], item["id"]))

    def call(self, db, call_id):
        row = self.store.get_call(db, call_id)
        if row is None:
            raise Missing("Call not found.")
        return row

    def snapshot(self, db, call_id):
        row = self.call(db, call_id)
        state = json.loads(row["state"])
        retailer = self.catalogue.retailers[row["retailer"]]
        prices = self.catalogue.products
        basket = state["basket"]
        summary = state["summary"]
        budget = state.get("budget_paise")
        return {
            "id": call_id, "version": row["version"], "status": row["status"],
            "started_at": row["started_at"], "retailer_id": retailer.id, "store_name": retailer.name,
            "distributor_id": retailer.distributor, "language": retailer.language,
            "locale": state["locale"], "mode": state["mode"], "phase": state["phase"],
            "verified": state["verified"], "outcome": state["outcome"], "revision": state["revision"],
            "lines": [prices[sku].line(qty) for sku, qty in basket.items()],
            "total_inr": rupees(sum(prices[sku].price * qty for sku, qty in basket.items())),
            "budget_inr": rupees(budget) if budget is not None else None,
            "budget_pending": bool(state.get("budget_pending")),
            "commercial_hold": bool(state.get("commercial_hold")),
            "readback": (
                {key: summary[key] for key in ("token", "revision", "acknowledged")}
                if summary else None
            ),
            "transcript": self.store.timeline(db, call_id),
            "order": self.store.find_order(db, call_id),
            "tasks": self.store.followups(db, call_id),
        }

    def get(self, call_id):
        with self.store.connection() as db:
            db.execute("BEGIN")
            return self.snapshot(db, call_id)

    def start(self, contact_id, at, mode, *, retry_of=None):
        retailer = self.catalogue.contacts.get(contact_id)
        if retailer is None:
            raise Missing("Synthetic contact not found.")
        if mode not in {"text", "browser", "sarvam", "local"}:
            raise ValueError("Choose a supported call mode.")
        if mode == "sarvam" and mode not in self.voices:
            raise ProviderError("Configure SARVAM_API_KEY on the server to use Sarvam voice.")
        if mode == "local" and mode not in self.voices:
            raise ProviderError("Start the simulator with downloaded models to use local voice.")
        call_id = str(uuid4())
        with self.store.write() as db:
            eligible, reason, _ = self.store.eligibility(db, retailer, at, retry_of=retry_of)
            if not eligible:
                raise Conflict(reason)
            db.execute(
                "INSERT INTO calls(id, retailer, started_at, status, state) VALUES (?, ?, ?, ?, ?)",
                (call_id, retailer.id, at.isoformat(), "ringing", json.dumps(new_state(retailer, mode))),
            )
            return self.snapshot(db, call_id)

    def answer(self, call_id):
        with self.store.write() as db:
            call = self.call(db, call_id)
            if call["status"] == "connected":
                return self.snapshot(db, call_id)
            if call["status"] != "ringing":
                raise Conflict("This simulated call has ended.")
            state = json.loads(call["state"])
            dialogue = Dialogue(self.catalogue, self.store, db, call, state)
            if self.store.is_suppressed(db, dialogue.retailer):
                dialogue.close("suppressed")
                self.store.save_call(db, call_id, "suppressed", state)
                return self.snapshot(db, call_id)
            self.store.complete_callback_attempt(db, call, "answered")
            greeting = dialogue.greeting()
            self.log_reply(db, call_id, state, greeting)
            self.store.save_call(db, call_id, "connected", state)
            return self.snapshot(db, call_id)

    def hang_up(self, call_id):
        with self.store.write() as db:
            call = self.call(db, call_id)
            if call["status"] in {"ringing", "connected"}:
                state = json.loads(call["state"])
                dialogue = Dialogue(self.catalogue, self.store, db, call, state)
                if call["status"] == "ringing":
                    self.store.complete_callback_attempt(db, call, "missed")
                outcome = dialogue.close("no_answer" if call["status"] == "ringing" else "hangup")
                self.store.save_call(db, call_id, outcome, state)
            return self.snapshot(db, call_id)

    def acknowledge(self, call_id, token, channel):
        with self.store.write() as db:
            call = self.call(db, call_id)
            state = json.loads(call["state"])
            summary = state["summary"]
            if call["status"] != "connected" or not summary or summary["token"] != token:
                raise Conflict("The read-back has changed. Use the latest summary.")
            expected = "read" if state["mode"] == "text" else "played"
            if channel != expected:
                raise Conflict("Finish the current read-back in the selected call mode.")
            if not summary["acknowledged"]:
                summary["acknowledged"] = True
                self.store.save_call(db, call_id, "connected", state)
            return self.snapshot(db, call_id)

    def turn(self, call_id, request_id, version, *, text="", audio=None, mime=None,
             source="text", speech_locale=None, low_confidence=False, heard_message_id=None):
        if audio is not None:
            # Preserve fingerprints for audio turns written by the previous release.
            fingerprint = hashlib.sha256(audio).hexdigest()
        else:
            identity = [text, source, speech_locale, low_confidence]
            if heard_message_id is not None:
                identity.append(heard_message_id)
            fingerprint = hashlib.sha256(json.dumps(identity, ensure_ascii=False).encode()).hexdigest()
        with self.store.connection() as db:
            db.execute("BEGIN")
            call = self.call(db, call_id)
            if self.store.turn_already_applied(db, call_id, request_id, fingerprint):
                return self.snapshot(db, call_id)
            if call["status"] != "connected" or version != call["version"]:
                raise Conflict("The call changed. Reload its latest state.")
            state = json.loads(call["state"])
            previous_reply = self.store.latest_reply(db, call_id) if source == "sarvam_audio" else None
            # The interpreter needs the question the retailer is answering, not just their words.
            last_prompt = (self.store.latest_reply(db, call_id) or {}).get("text", "")

        # Provider I/O occurs before the write lock. A version check below protects against races.
        voice = self.voices.get(state["mode"])
        if audio is None and source == "sarvam_audio" and state["mode"] != "sarvam":
            raise Conflict("Start a Sarvam call to submit its live transcript.")
        if audio is not None:
            if not voice:
                raise Conflict("Start a voice call with a server speech engine to submit microphone audio.")
            text, speech_locale = voice.transcribe(audio, mime, state["locale"])
            source = state["mode"] + "_audio"
        speech_locale = speech_locale if speech_locale in LOCALES else None
        interrupted = previous_reply is not None and previous_reply.get("message_id") != heard_message_id
        replay = False
        if interrupted or low_confidence:
            turn = rule_turn("" if low_confidence else text, state, self.catalogue, speech_locale=speech_locale)
            replay = interrupted and not can_interrupt(turn, text, state)
        elif voice:
            turn = voice.interpret(text, state, self.catalogue, speech_locale, last_prompt=last_prompt)
        else:
            turn = rule_turn(text, state, self.catalogue, speech_locale=speech_locale)
        with self.store.write() as db:
            call = self.call(db, call_id)
            if self.store.turn_already_applied(db, call_id, request_id, fingerprint):
                return self.snapshot(db, call_id)
            if call["status"] != "connected" or call["version"] != version:
                raise Conflict("The call changed while processing this turn. Use its latest state.")
            dialogue = Dialogue(self.catalogue, self.store, db, call, state)
            self.store.log(db, call_id, "retailer", text or "Unclear audio", turn.locale or state["locale"], {
                "source": source, "intent": "interrupted_prompt" if replay else turn.intent, "interpreter": turn.source,
            })
            if replay:
                summary = state["summary"]
                if summary and summary["token"] == previous_reply.get("readback_token"):
                    summary["acknowledged"] = False
                opening_prompt = state["phase"] == "verify" or (
                    state["phase"] == "permission" and not state["needs_language"]
                )
                if opening_prompt and not state["pending"]:
                    reply = dialogue.retry_opening(heard=False)
                else:
                    reply = previous_reply["text"]
            else:
                reply = dialogue.handle(turn, text)
            self.log_reply(db, call_id, state, reply)
            self.store.save_call(db, call_id, state["outcome"] or "connected", state)
            result = self.snapshot(db, call_id)
            self.store.record_turn(db, call_id, request_id, fingerprint, result["version"])
            return result

    def audio_message(self, call_id, message_id):
        call = self.get(call_id)
        voice = self.voices.get(call["mode"])
        if not voice:
            raise Conflict("The server speech engine for this call is unavailable.")
        for message in call["transcript"]:
            if message["role"] == "agent" and message.get("message_id") == message_id:
                return voice, message
        raise Missing("Agent audio message not found.")

    def order(self, call_id):
        with self.store.connection() as db:
            self.call(db, call_id)
            order = self.store.find_order(db, call_id)
            if not order:
                raise Missing("This call has no confirmed order.")
            return order

    def recent(self):
        with self.store.connection() as db:
            return [
                {"id": row["id"], "store_name": self.catalogue.retailers[row["retailer"]].name,
                 "status": row["status"], "started_at": row["started_at"]}
                for row in db.execute("SELECT * FROM calls ORDER BY rowid DESC LIMIT 12")
            ]

    def log_reply(self, db, call_id, state, text):
        detail = {"message_id": uuid4().hex}
        if state["summary"] and not state["summary"]["acknowledged"]:
            detail["readback_token"] = state["summary"]["token"]
        self.store.log(db, call_id, "agent", text, state["locale"], detail)
