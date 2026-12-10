"""Call flow and retail policy. These rules own all transactional actions."""

from dataclasses import asdict, replace
from datetime import datetime, time, timedelta
from functools import cached_property
import re
from uuid import uuid4

from .catalogue import IST, LANGUAGES, rupees
from .interpret import (
    SIZE_RE, VARIANTS, VERB_DO, BRAND_FORMS, CATEGORIES, CORRECTION, alias_text, canonical_size, OFFER_REFUSAL, OPENING_HESITATION, OTHER_COMPANIES, Edit, any_phrase, category_of,
    is_order_confirmation,
    match_products, normalize, parse_number,
)
from .prompts import (
    choice_list, join_all, pretty_invoice, range_name, say, spoken_category, spoken_pack, spoken_product, spoken_unit,
)

RESTATEMENT = ("bola", "bola na", "बोला", "kaha", "कहा", "i said", "i told", "already said", "told you", "as i said")
ANSWERABLE = {"discover", "quote", "browse", "product_question", "demand", "basket_question", "total_question",
              "discount", "recommend", "identity_question"}
QUESTION_INTENTS = {"identity_question", "total_question", "basket_question", "product_question"}
ORDER_LINE_PENDING = {"product", "quantity", "stock"}


def new_state(retailer, mode):
    return {
        "locale": retailer.locale, "mode": mode, "phase": "ringing", "verified": False,
        "contact_store": retailer.name,
        "basket": {}, "revision": 0, "summary": None, "focus": None,
        "offer": None, "pending": None, "offered_trial": False, "needs_language": retailer.language not in LANGUAGES,
        "misunderstandings": 0, "outcome": None, "checkout_hold": False,
        "commercial_hold": False, "budget_paise": None, "budget_pending": False,
    }


def callback_time(text, now):
    normalized = normalize(text)
    if any_phrase(normalized, (
        "maybe", "not sure", "next week", "monday", "tuesday", "wednesday",
        "thursday", "friday", "saturday", "sunday", "day after tomorrow", "not at", "before",
    )):
        return None
    tomorrow = any_phrase(normalized, ("tomorrow", "kal", "कल", "நாளை"))
    afternoon = any_phrase(normalized, ("afternoon", "evening", "शाम", "shaam", "மாலை"))
    candidates = list(re.finditer(r"(?<!\S)(\d{1,2})(?::(\d{2}))?\s*(am|pm)?(?!\S)", normalized))
    if len(candidates) > 1 or any_phrase(normalized, ("or", "between", "या", "அல்லது")):
        return None
    if candidates:
        match = candidates[-1]
        hour, minute, meridiem = int(match[1]), int(match[2] or 0), match[3]
    else:
        spoken_clock = re.search(
            r"(?<!\S)(?:at|after|baje|बजे)\s+(\S+(?:\s+\S+)?)(?:\s+(am|pm))?(?!\S)", normalized,
        )
        if not spoken_clock:
            return None
        hour = parse_number(spoken_clock[1])
        if hour is None:
            hour = parse_number(spoken_clock[1].split()[0])
        if hour is None:
            return None
        minute = 0
        period = re.search(r"(?<!\S)(am|pm)(?!\S)", spoken_clock[0])
        meridiem = spoken_clock[2] or (period[1] if period else None)
    if meridiem and not 1 <= hour <= 12 or minute > 59 or hour > 23:
        return None
    if meridiem:
        hour = hour % 12 + (12 if meridiem == "pm" else 0)
    elif afternoon or hour < 9:
        hour = hour % 12 + 12
    if not 9 <= hour < 20:
        return None
    day = now.date() + timedelta(days=tomorrow)
    due = datetime.combine(day, time(hour, minute), IST)
    if any_phrase(normalized, ("after", "ke baad", "के बाद", "பிறகு")):
        due += timedelta(minutes=15)
    return due if now < due and due.time() < time(20) else None


class Dialogue:
    def __init__(self, catalogue, store, db, call, state):
        self.catalogue = catalogue
        self.store = store
        self.db = db
        self.call = call
        self.state = state
        self.retailer = catalogue.retailers[call["retailer"]]
        self.started_at = datetime.fromisoformat(call["started_at"])
        self.basket = state["basket"]

    @cached_property
    def stock(self):
        return self.store.stock(self.db, self.retailer.distributor)

    @cached_property
    def purchases(self):
        return self.store.purchase_history(self.db, self.retailer, self.started_at)

    @property
    def locale(self):
        return self.state["locale"]

    def reply(self, key, **fields):
        return say(self.locale, key, **fields)

    def label(self, sku):
        return spoken_product(self.locale, self.catalogue.products[sku])

    def close(self, outcome):
        self.state.update(phase="closed", outcome=outcome, summary=None, offer=None, pending=None, paired_order=[],
                          queued=[])
        if outcome != "order_captured":
            self.basket.clear()
        return outcome

    def greeting(self):
        self.state["phase"] = "verify"
        return self.reply("verify", store=self.retailer.name)

    def retry_opening(self, *, heard):
        misses = self.state.get("opening_misses", 0) + int(heard)
        self.state["opening_misses"] = misses
        if misses >= 4:
            self.close("hangup")
            return self.reply("opening_end")
        if misses == 3:
            # One last, very simple yes/no before giving up on a noisy line.
            return self.reply(f"{self.state['phase']}_last", store=self.retailer.name)
        alternate = not self.state.get("opening_alternate", False)
        self.state["opening_alternate"] = alternate
        phase = self.state["phase"]
        return self.reply(f"{phase}_{'again' if alternate else 'clarify'}", store=self.retailer.name)

    def refresh_draft(self):
        self.state["revision"] += 1
        self.state["summary"] = None

    @property
    def total(self):
        return sum(self.catalogue.products[sku].price * qty for sku, qty in self.basket.items())

    def budget_reply(self, total):
        return self.reply("budget_exceeded", budget=rupees(self.state["budget_paise"]), total=rupees(total))

    def checkout_blocker(self):
        if self.state.get("commercial_hold"):
            return self.reply("condition_hold")
        if self.state.get("budget_pending"):
            return self.reply("budget_ask")
        budget = self.state.get("budget_paise")
        if budget is not None and self.total > budget:
            return self.budget_reply(self.total)
        if self.state.get("checkout_hold"):
            return self.reply("hold_order")
        if self.state.get("paired_order"):
            return self.pending_question()
        return None

    def readback(self):
        blocker = self.checkout_blocker()
        if blocker:
            self.state["summary"] = None
            return blocker
        if not self.basket:
            self.state["summary"] = None
            return self.reply("empty")
        self.state["pending"] = None
        self.state["offer"] = None
        self.state["summary"] = {
            "token": uuid4().hex, "revision": self.state["revision"], "acknowledged": False,
            "prices": {sku: self.catalogue.products[sku].price for sku in self.basket},
        }
        return pretty_invoice(self.catalogue, self.basket, self.locale)

    def next_after_edit(self):
        if not self.basket:
            return self.reply("empty")
        if not self.state["offered_trial"] and self.state.get("budget_paise") is None:
            self.state["offered_trial"] = True
            product, kind = self.catalogue.companion(
                self.retailer, self.basket, self.stock, self.purchases, self.started_at.date(),
            )
            if product:
                if kind == "replenishment":
                    last = self.purchases[product.sku].last_quantity
                    quantity = min(max(last, product.minimum), self.stock[product.sku])
                    self.state["offer"] = {"kind": "companion", "sku": product.sku, "quantity": quantity}
                    return self.prior_offer(product.sku, last, quantity)
                quantity = min(max(2, product.minimum), self.stock[product.sku])
                self.state["offer"] = {"kind": "trial", "sku": product.sku, "quantity": quantity}
                return self.reply("trial", quantity=quantity, product=self.label(product.sku), price=rupees(product.price))
        return self.readback()

    def request_human(self, reason, text):
        self.store.followup(self.db, self.call["id"], self.retailer, "human", f"{reason}: {text[:240]}")
        self.close("escalated")
        return self.reply("complaint" if reason == "Delivery complaint" else "human")

    def offer_human(self, reason, utterance):
        self.state["pending"] = {"kind": "human_offer", "reason": reason, "utterance": utterance}

    def set_budget(self, amount):
        self.state["budget_pending"] = amount is None
        self.state["pending"] = None
        if amount is None:
            return self.reply("budget_ask")
        self.state["budget_paise"] = amount
        if self.total > amount:
            return self.budget_reply(self.total)
        reply = self.reply("budget_set", budget=rupees(amount))
        return reply + " " + (self.readback() if self.basket else self.reply("needs"))

    def request_callback(self, utterance):
        self.state["offer"] = None
        text = normalize(utterance)
        pending = (self.state["pending"] or {}).get("kind") == "callback"
        supplied_time = any_phrase(
            text, ("after", "at", "tomorrow", "am", "pm", "baje", "बजे", "kal", "कल", "மணிக்கு", "நாளை"),
        ) or ":" in text
        due = callback_time(utterance, self.started_at) if pending or supplied_time else None
        if due is None:
            self.state["pending"] = {"kind": "callback"}
            return self.reply("busy_retry" if pending else "busy")
        self.store.followup(self.db, self.call["id"], self.retailer, "callback", "Retailer requested callback", due)
        self.close("callback_queued")
        return self.reply("callback", when=due.strftime("%d %b, %H:%M"))

    def handle(self, turn, utterance):
        previous_summary = self.state["summary"]
        previous_offer = self.state["offer"]
        self.state["locale"] = turn.locale or self.locale
        intent = turn.intent
        if intent not in {"unknown", "unclear"}:
            self.state["misunderstandings"] = 0
        if intent != "affirm":
            self.state["summary"] = None
        if intent not in {"affirm", "decline"} | QUESTION_INTENTS:
            self.state["offer"] = None
            if (self.state["pending"] or {}).get("kind") == "human_offer":
                self.state["pending"] = None

        if intent == "opt_out":
            self.store.suppress(self.db, self.call["id"], self.retailer)
            self.close("suppressed")
            return self.reply("opt_out")
        if intent == "wrong_contact" or (self.state["phase"] == "verify" and intent == "decline"):
            self.close("wrong_contact")
            return self.reply("wrong")
        if intent in {"human", "complaint"}:
            reason = "Delivery complaint" if intent == "complaint" else "Sales representative requested"
            condition = self.state.get("commercial_hold")
            if intent == "human" and isinstance(condition, str) and condition:
                return self.request_human("Conditional order", condition)
            return self.request_human(reason, utterance)
        pending = self.state["pending"] or {}
        if intent == "callback" or (pending.get("kind") == "callback" and intent in {"unknown", "unclear"}):
            return self.request_callback(utterance)
        if intent == "identity_question":
            intro = self.reply("who_am_i")
            if self.state["phase"] == "verify":
                return intro + " " + self.reply("verify_again", store=self.retailer.name)
            if self.state["phase"] == "permission":
                if self.state["needs_language"]:
                    return intro + " " + self.reply("language_offer", language=self.retailer.language)
                return intro + " " + self.reply("permission")
            return intro + " " + self.resume()
        if self.state["phase"] == "verify":
            if intent in {"affirm", "identity"}:
                self.state["verified"] = True
                self.state.update(phase="permission", opening_misses=0, opening_alternate=False)
                if self.state["needs_language"]:
                    return self.reply("language_offer", language=self.retailer.language)
                return self.reply("permission")
            return self.retry_opening(heard=True)
        if self.state["phase"] == "permission":
            if intent == "decline":
                self.close("declined")
                return self.reply("close")
            if self.state["needs_language"] and not turn.explicit_language and intent != "language":
                return self.reply("language_offer", language=self.retailer.language)
            self.state["needs_language"] = False
            if intent == "language":
                return self.reply("language") + " " + self.reply("permission")
            if intent in {"affirm", "permission_granted", "recommend", "edit", "paired_order", "paired_choice", "discover", "quote", "budget", "shelf_stock",
                          "conditional_order", "product_information", "service_question", "margin_question",
                          "message_question", "repeat_line", "discount"}:
                self.state["phase"] = "shop"
                if intent in {"affirm", "permission_granted"}:
                    return self.reply("needs")
            else:
                return self.retry_opening(heard=True)

        if intent == "identity":
            if pending.get("kind") in {"product", "quantity", "stock"}:
                return self.pending_question()
            return self.readback() if self.basket else self.reply("needs")
        if intent == "insight":
            self.store.followup(self.db, self.call["id"], self.retailer, "insight", utterance[:240])
            self.close("insight_recorded")
            return self.reply("insight")
        if intent == "decline":
            offer = self.state["offer"]
            declines_add_on = normalize(utterance) in {
                "no", "nope", "no thanks", "no thank you", "nahi", "nahin", "नहीं", "இல்லை", "வேண்டாம்",
                "no livon", "no add on", "skip the add on", "no extra",
            }
            if offer and declines_add_on:
                self.state.update(offer=None, pending=None)
                return self.readback() if self.basket else self.reply("needs")
            if pending.get("kind") == "human_offer":
                self.state["pending"] = None
                return self.readback() if self.basket else self.reply("needs")
            unfinished = pending.get("kind") in ORDER_LINE_PENDING or self.state.get("paired_order")
            if self.state["phase"] == "shop" and (self.basket or unfinished):
                # A "no" in the middle of an order answers the last question. It never discards the basket.
                self.state.update(pending=None, paired_order=[], offer=None, queued=[])
                if pending.get("kind") in {"quantity", "stock"} and pending.get("sku") not in self.basket:
                    skipped = self.reply("skip_line", product=self.label(pending["sku"]))
                    return skipped + " " + self.resume()
                if previous_summary:
                    self.state["checkout_hold"] = True
                    return self.reply("hold_order")
                return self.readback() if self.basket else self.reply("needs")
            self.close("declined")
            return self.reply("close")
        if intent == "skip_offer":
            return self.reply("skip_offer") + " " + (self.readback() if self.basket else self.reply("needs"))
        if intent == "cancel":
            self.close("declined")
            return self.reply("close")
        if intent == "hold_order":
            self.state["checkout_hold"] = bool(self.basket)
            self.state["pending"] = None
            return self.reply("hold_order") if self.basket else self.reply("needs")
        if intent == "conditional_order":
            self.state["commercial_hold"] = utterance[:240]
            self.offer_human("Conditional order", utterance)
            return self.reply("conditional_order")
        if intent == "release_condition":
            if not self.state.get("commercial_hold"):
                return self.reply("clarify")
            self.state["commercial_hold"] = False
            self.state["checkout_hold"] = bool(self.basket)
            self.state["pending"] = None
            return self.reply("repeat_request")
        if intent == "budget":
            return self.set_budget(turn.budget_paise)
        if intent == "language":
            reply = self.reply("language")
            if self.basket and not self.state["pending"]:
                return reply + " " + self.readback()
            return reply + " " + self.reply("needs")
        if intent == "affirm":
            return self.positive_answer(utterance, previous_summary)
        if intent == "summary":
            # "That's all" or "read it back" ends any half-finished line instead of repeating its question.
            if pending.get("kind") in ORDER_LINE_PENDING or self.state.get("paired_order"):
                if not self.basket:
                    return self.pending_question()
                self.state.update(pending=None, paired_order=[], queued=[])
            return self.readback()
        if intent == "basket_question":
            return self.answer_basket_question(utterance)
        if intent == "total_question":
            if not self.basket:
                return self.reply("empty")
            if pending.get("kind") in ORDER_LINE_PENDING or self.state.get("paired_order") or self.state["offer"]:
                return self.reply("running_total", total=rupees(self.total)) + " " + self.resume()
            return self.readback()
        if intent == "product_question":
            return self.describe_product(turn.edits[0] if turn.edits else Edit())
        if intent == "browse":
            return self.browse_stock(utterance)
        if intent == "demand":
            return self.in_demand(utterance)
        if intent in {"discount", "product_information", "service_question", "margin_question", "message_question"}:
            reason = {
                "discount": "Discount or scheme", "product_information": "Product label or specification",
                "service_question": "Delivery, order status or credit",
                "margin_question": "Commercial comparison", "message_question": "Channel preference",
            }[intent]
            self.offer_human(reason, utterance)
            return self.reply(intent)
        if intent == "shelf_stock":
            return self.reply("shelf_stock")
        if intent == "repeat_line":
            return self.catalogue_answer(replace(turn, intent="recommend")) if turn.edits else self.reply("repeat_named_product")
        if intent == "larger_pack":
            return self.larger_pack(turn.edits)
        if intent == "needs":
            return self.reply("needs")
        if intent == "continue":
            if pending.get("kind") in ORDER_LINE_PENDING:
                return self.pending_question()
            if (previous_summary and self.basket and previous_summary["acknowledged"]
                    and any_phrase(normalize(utterance), ("go ahead",))):
                return self.approve_order(previous_summary)
            return self.readback() if self.basket else self.reply("needs_example")
        if intent == "paired_order":
            if self.state.get("commercial_hold") or self.state.get("budget_pending"):
                return self.reply("condition_hold" if self.state.get("commercial_hold") else "budget_ask")
            self.state["paired_order"] = [asdict(edit) for edit in turn.edits]
            self.state.update(pending=None, focus=None)
            for edit in turn.edits:
                candidates, _ = match_products(self.catalogue, edit.product)
                if len(candidates) == 1:
                    return self.edit_order((edit,))
            return self.choose_paired_pack(introduce=True)
        if intent == "paired_choice":
            return self.pending_question() if self.state.get("paired_order") else self.reply("paired_choice")
        if intent == "paired_quantity":
            qty = turn.edits[0].quantity
            if qty is None or qty <= 0:
                return self.pending_question()
            for edit in self.state.get("paired_order", []):
                edit.update(quantity=qty, unit="pack")
            if pending.get("sku"):
                return self.edit_order(turn.edits)
            return self.reply("each_quantity", quantity=qty) + " " + self.choose_paired_pack()
        if intent in {"unknown", "unclear"}:
            if intent == "unclear" and not normalize(utterance) and self.state["phase"] == "shop":
                if previous_summary:
                    self.state["summary"] = previous_summary
                return self.reply("silence")
            if (intent == "unknown" and previous_summary and previous_summary["acknowledged"] and not pending
                    and self.basket and previous_summary["revision"] == self.state["revision"]
                    and self.state["misunderstandings"] < 2
                    and not any_phrase(normalize(utterance), OPENING_HESITATION + ("see", "dekhte", "देखते", "sochta", "सोच"))):
                self.state["misunderstandings"] += 1
                self.state["summary"] = previous_summary
                return self.reply("confirm_ask")
            self.state["misunderstandings"] += 1
            if pending.get("kind") in ORDER_LINE_PENDING or self.state.get("paired_order"):
                if self.state["misunderstandings"] < 2:
                    return self.pending_question()
                # Asking the same question a third time does not help. Drop it and offer other help.
                self.state.update(pending=None, paired_order=[], queued=[])
            focus = self.state["focus"]
            if focus and re.search(r"\d", utterance):
                # A number was heard: ask for the count plainly rather than offering a representative.
                self.state["pending"] = {"kind": "quantity", "sku": focus}
                return self.reply("count_only", product=self.label(focus))
            misses = self.state["misunderstandings"]
            if misses >= 5:
                # Never loop: a person finishes the order instead.
                self.request_human("Assistant could not understand the retailer", utterance)
                return self.reply("handover")
            if misses == 3:
                return self.reply("stuck")
            if misses >= 2 or (intent == "unknown" and self.state["mode"] != "sarvam"):
                self.state["pending"] = {"kind": "human_offer"}
                return self.reply("unknown")
            return self.reply("clarify_need" if self.state["mode"] == "sarvam" else "clarify")
        if intent in {"quote", "discover", "recommend"}:
            return self.catalogue_answer(turn)
        if intent == "missed_question":
            question = self.state.pop("deferred_question", "")
            if question:
                return self.answer_followup(question) or self.reply("repeat_question")
            return self.reply("repeat_question")
        if intent == "edit" and turn.followup:
            # Take the order first, then answer the question asked in the same sentence.
            offered_before = self.state["offered_trial"]
            before = dict(self.basket)
            reply = self.edit_order(turn.edits)
            if self.state["pending"] or self.state.get("queued") or self.state.get("paired_order"):
                self.state["deferred_question"] = turn.followup
                return reply
            changed = [sku for sku in self.basket if before.get(sku) != self.basket[sku]]
            self.state.update(offer=None, summary=None, offered_trial=offered_before)
            answer = self.answer_followup(turn.followup)
            prefix = self.added_prefix(changed)
            if prefix and answer.startswith("जी, "):
                answer = answer[len("जी, "):]
            return (prefix + answer) if answer else reply
        if intent == "edit":
            bare = len(turn.edits) == 1 and not turn.edits[0].product and turn.edits[0].operation == "set"
            correction = any_phrase(normalize(utterance), CORRECTION + ("actually", "instead", "switch"))
            focus = self.state["focus"]
            spoken = {parse_number(word) for word in VERB_DO.sub(" ", normalize(utterance)).split()}
            about_offer = bool(previous_offer and previous_offer.get("quantity") in spoken)
            restated = bare and not about_offer and focus in self.basket and (
                self.basket[focus] == turn.edits[0].quantity or any_phrase(normalize(utterance), RESTATEMENT))
            if previous_offer and restated and self.basket.get(focus) == turn.edits[0].quantity:
                # "I said 25" repeats the line just taken. Confirm it and keep the offer open.
                self.state["offer"] = previous_offer
                kept = self.reply("line_kept", product=self.label(focus), quantity=self.basket[focus])
                return kept + " " + self.resume()
            if previous_offer and bare and not correction and not restated and (
                    turn.edits[0].quantity or turn.edits[0].unit != "pack"):
                # "Give me 2" right after an offer refers to the offered item, not the last product discussed.
                self.state["pending"] = {"kind": "quantity", "sku": previous_offer["sku"]}
                self.state["focus"] = previous_offer["sku"]
            if pending.get("catalogue_intent") and all(
                edit.quantity is None and edit.unit == "pack" and edit.operation == "set" for edit in turn.edits
            ):
                if pending["catalogue_intent"] == "larger_pack":
                    return self.larger_pack(turn.edits)
                return self.catalogue_answer(replace(turn, intent=pending["catalogue_intent"]))
            return self.edit_order(turn.edits)
        return self.reply("clarify")

    def approve_order(self, summary):
        blocker = self.checkout_blocker()
        if blocker:
            self.state["summary"] = None
            return blocker
        if not summary or not summary["acknowledged"] or summary["revision"] != self.state["revision"]:
            return self.readback()
        order, shortages = self.store.commit_order(
            self.db, self.call, self.retailer, self.basket, summary["revision"], summary["prices"],
        )
        if shortages:
            for sku in shortages:
                del self.basket[sku]
            self.refresh_draft()
            if len(shortages) > 1:
                self.state["focus"] = None
                items = ". ".join(f"{self.label(sku)}, {self.stock[sku]}" for sku in shortages)
                reply = self.reply("stock_changed", items=items)
                return reply + " " + (self.readback() if self.basket else self.reply("needs"))
            sku = shortages[0]
            self.state["focus"] = sku
            self.state["pending"] = {"kind": "stock", "sku": sku}
            return self.reply("too_many", product=self.label(sku), available=self.stock.get(sku, 0),
                              unit=spoken_unit(self.locale, self.catalogue.products[sku]))
        self.close("order_captured")
        return self.reply("confirmed", total=order["order_value_inr"])

    def positive_answer(self, utterance, summary):
        # A structured interpretation alone never authorizes an order.
        pending = self.state["pending"] or {}
        if pending.get("kind") == "human_offer":
            if any_phrase(normalize(utterance), ("place the order", "place it", "confirm the order",
                                                 "order laga", "order place", "ऑर्डर कर", "ஆர்டர் செய்யுங்கள்")):
                return self.reply("conditional_order" if self.state.get("commercial_hold") else "unknown")
            return self.request_human(pending.get("reason", "Agent offered follow-up"), pending.get("utterance", utterance))
        if self.state.get("commercial_hold"):
            return self.reply("condition_hold")
        if self.state.get("budget_pending"):
            return self.reply("budget_ask")
        offer = self.state["offer"]
        if offer:
            self.state["offer"] = None
            if offer.get("quantity") is None:
                self.state["pending"] = {"kind": "quantity", "sku": offer["sku"]}
                self.state["focus"] = offer["sku"]
                return self.reply("quantity", product=self.label(offer["sku"]))
            issue = self.apply_quantity(offer["sku"], offer["quantity"], "pack", "set")
            return issue or self.readback()
        if pending.get("kind") == "stock" and pending.get("sku"):
            # The agent offered the distributor's remaining units; a plain yes accepts that number.
            sku = pending["sku"]
            self.state["pending"] = {"kind": "quantity", "sku": sku}
            return self.edit_order((Edit(sku, self.stock[sku]),))
        confirming = is_order_confirmation(normalize(utterance))
        if self.basket and confirming and pending.get("kind") in {"product", "quantity"} | {None}:
            # "Order लगा दीजिए" ends a side question; the retailer wants the order as it stands.
            self.state.update(pending=None, paired_order=[], queued=[])
            pending = {}
        if self.basket and not pending:
            if confirming:
                return self.approve_order(summary)
            if summary and summary["acknowledged"] and summary["revision"] == self.state["revision"]:
                # A soft "ok" after a heard read-back gets a short yes/no question, not the whole summary again.
                self.state["summary"] = summary
                return self.reply("confirm_ask")
            return self.readback()
        if pending:
            return self.pending_question()
        return self.reply("needs")

    def resolve(self, edit, *, prefer_current=True):
        pending = self.state["pending"] or {}
        focus = self.state["focus"]
        if edit.product:
            restriction = pending.get("choices", ()) if pending.get("kind") == "product" else ()
            candidates, _ = match_products(self.catalogue, edit.product, restriction)
            if not candidates:
                candidates, _ = match_products(self.catalogue, edit.product)
            if not candidates and focus and not restriction:
                focused, _ = match_products(self.catalogue, edit.product, (focus,))
                candidates = focused
            if not candidates and self.basket and not restriction:
                candidates, _ = match_products(self.catalogue, edit.product, tuple(self.basket))
            if not candidates and focus and not restriction:
                # "500 ml के 10" while discussing Parachute 200 ml means the Parachute 500 ml pack.
                family = tuple(sku for sku, product in self.catalogue.products.items()
                               if product.name == self.catalogue.products[focus].name)
                candidates, _ = match_products(self.catalogue, edit.product, family)
            if not prefer_current:
                return candidates
            in_basket = [product for product in candidates if product.sku in self.basket]
            named_sizes = {product.pack for product in candidates if product.pack in normalize(edit.product)}
            if len(candidates) > 1 and len(in_basket) == 1 and not named_sizes and not restriction:
                # "Parachute coconut oil 30 कर दो" changes the Parachute line already in the order.
                candidates = in_basket
            current = pending.get("sku") or focus
            if len(candidates) > 1 and current in {product.sku for product in candidates}:
                # "Set Wet" while discussing Set Wet Deodorant means the deodorant, not a new choice.
                named, _ = match_products(self.catalogue, edit.product)
                if not any(product.pack in normalize(edit.product) for product in named if product.sku != current):
                    candidates = [self.catalogue.products[current]]
            if edit.unit == "litre" and len(candidates) > 1 and not restriction:
                one_litre = [product for product in candidates if product.sku == "P006"]
                if one_litre and {product.sku for product in candidates} == {"P006", "P007"}:
                    if self.stock.get("P006", 0) >= (edit.quantity or 1):
                        candidates = one_litre
            return candidates
        sku = pending.get("sku") or focus
        if pending.get("kind") == "product" and pending.get("choices"):
            return [self.catalogue.products[sku] for sku in pending["choices"]]
        if not pending.get("sku") and len(self.basket) > 1:
            return [self.catalogue.products[sku] for sku in self.basket]
        return [self.catalogue.products[sku]] if sku else []

    def pending_question(self):
        pending = self.state["pending"] or {}
        if pending.get("kind") in {"quantity", "stock"} and pending.get("sku"):
            product = self.label(pending["sku"])
            if pending["kind"] == "stock":
                return self.reply("too_many", product=product, available=self.stock[pending["sku"]],
                                  unit=spoken_unit(self.locale, self.catalogue.products[pending["sku"]]))
            return self.reply("quantity_clarify", product=product)
        if pending.get("choices"):
            products = [self.catalogue.products[sku] for sku in pending["choices"][:5]]
            hint = not pending.get("pack_hint", False)
            pending["pack_hint"] = hint
            if hint:
                return self.reply("pack_clarify", options=choice_list(self.locale, products))
            return self.reply("pack_retry", example=self.label(products[0].sku))
        if self.state.get("paired_order"):
            return self.choose_paired_pack()
        return self.reply("clarify")

    def choose_paired_pack(self, *, introduce=False):
        # Settle one product family at a time so the retailer hears a short, answerable choice.
        groups = self.state["paired_order"]
        products = match_products(self.catalogue, groups[0]["product"])[0]
        self.state["focus"] = None
        choice = self.ask_pack(products, Edit())
        return self.reply("paired_intro", question=choice) if introduce else choice

    def ask_pack(self, candidates, edit, *, catalogue_intent=None):
        self.state["pending"] = {
            "kind": "product", "choices": [p.sku for p in candidates], "previous": asdict(edit),
            "catalogue_intent": catalogue_intent,
        }
        if not candidates:
            return self.reply("clarify")
        limit = 5 if self.state.get("paired_order") else 4
        return self.reply("choose", options=choice_list(self.locale, candidates[:limit]))

    def answer_basket_question(self, utterance):
        if self.state["offer"] and any_phrase(normalize(utterance), OFFER_REFUSAL + ("no", "नहीं", "nahi")):
            self.state["offer"] = None
        if not self.basket:
            return self.reply("empty")
        products, reference = match_products(self.catalogue, utterance, tuple(self.basket))
        pending = self.state["pending"] or {}
        unfinished = pending.get("kind") in ORDER_LINE_PENDING or self.state.get("paired_order") or self.state["offer"]
        if not reference:
            if not unfinished:
                return self.readback()
            products = [self.catalogue.products[sku] for sku in self.basket]
        lines = [self.reply("line", product=self.label(product.sku), quantity=self.basket[product.sku],
                            unit=spoken_unit(self.locale, product)) for product in products if product.sku in self.basket]
        if not lines:
            missing = products[0] if len(products) == 1 else None
            if missing and not unfinished:
                self.state["offer"] = {"kind": "lookup", "sku": missing.sku, "quantity": None}
            if not unfinished:
                return self.reply("draft_missing")
            return self.reply("draft_missing_short") + " " + self.resume()
        return self.reply("draft_listing", items=join_all(self.locale, lines)) + " " + self.resume()

    def resume(self):
        """Hand the conversation back with the one question that is still open."""
        pending = self.state["pending"] or {}
        if pending.get("kind") in ORDER_LINE_PENDING or self.state.get("paired_order"):
            return self.pending_question()
        offer = self.state["offer"]
        if offer:
            product = self.catalogue.products[offer["sku"]]
            if offer["kind"] == "trial":
                return self.reply("trial", quantity=offer["quantity"], product=self.label(product.sku),
                                  price=rupees(product.price))
            if offer["kind"] in {"companion", "replenishment"} and product.sku in self.purchases:
                return self.prior_offer(product.sku, self.purchases[product.sku].last_quantity, offer["quantity"])
            return self.reply("add_question", product=self.label(product.sku))
        if self.basket:
            return self.reply("anything_else")
        return self.reply("needs")

    def prior_offer(self, sku, last, quantity):
        key = "prior_limited" if quantity < last else "prior"
        return self.reply(key, product=self.label(sku), last=last, quantity=quantity,
                          unit=spoken_unit(self.locale, self.catalogue.products[sku]))

    def describe_product(self, edit):
        products = match_products(self.catalogue, edit.product)[0] if edit.product else []
        if not products and self.state["focus"]:
            products = [self.catalogue.products[self.state["focus"]]]
        if not products:
            return self.reply("no_recommendation")
        names = list(dict.fromkeys(product.name for product in products))
        if len(names) > 1:
            products = [product for product in products if product.name == names[0]]
        details = ", ".join(
            self.reply("pack_price", pack=spoken_pack(self.locale, product), price=rupees(product.price))
            + ("" if self.stock.get(product.sku, 0) >= product.minimum else " " + self.reply("not_in_stock"))
            for product in products[:3]
        )
        info = self.reply("product_info", name=names[0], category=spoken_category(self.locale, products[0]),
                          details=details)
        offer = self.state["offer"]
        if offer and offer["sku"] in {product.sku for product in products}:
            return info + " " + self.resume()
        stocked = [product for product in products if self.stock.get(product.sku, 0) >= product.minimum]
        if len(stocked) == 1:
            self.state["offer"] = {"kind": "lookup", "sku": stocked[0].sku, "quantity": None}
            self.state["focus"] = stocked[0].sku
            return info + " " + self.reply("add_question", product=self.label(stocked[0].sku))
        if stocked:
            self.state["offer"] = None
            self.state["pending"] = {"kind": "product", "choices": [p.sku for p in stocked], "previous": asdict(Edit()),
                                     "catalogue_intent": None}
            return info + " " + self.reply("add_any")
        return info + " " + self.resume()

    def stocked(self, keep=lambda product: True):
        return [product for product in self.catalogue.products.values()
                if self.stock.get(product.sku, 0) >= product.minimum and keep(product)]

    def browse_stock(self, utterance):
        text = normalize(utterance)
        if any_phrase(text, OTHER_COMPANIES):
            return self.reply("stock_coverage")
        category, keep = category_of(text)
        brands = {brand for form, brand in BRAND_FORMS.items() if any_phrase(text, (form,))}
        if not category and not brands:
            return self.range_overview()
        variant = next((word for word, terms in VARIANTS if word != "coconut oil" and any_phrase(text, terms)), None)
        if variant and not category and not brands:
            category, keep = "oil", next(rule for name, _, rule in CATEGORIES if name == "oil")
        stocked = self.stocked(lambda product: (not keep or keep(product)) and (not brands or product.brand in brands)
                               and (not variant or variant in product.name.casefold()))
        in_draft = {self.catalogue.products[sku].name for sku in self.basket}
        options = list(dict.fromkeys(product.name for product in stocked if product.name not in in_draft))
        if not options:
            return self.reply("browse_empty" if not stocked else "browse_no_more")
        single = [product for product in stocked if product.name == options[0]]
        if len(options) == 1 and len(single) == 1:
            # Only one product fits: give its stock straight away.
            product = single[0]
            self.state.update(focus=product.sku, pending={"kind": "quantity", "sku": product.sku})
            return self.reply("catalogue", product=self.label(product.sku), unit=spoken_unit(self.locale, product),
                              available=self.stock[product.sku])
        items = join_all(self.locale, options[:6])
        if category:
            return self.reply("browse_range", range=range_name(self.locale, category), items=items)
        return self.reply("browse_items", items=items)

    def range_overview(self):
        """For "what do you have?", name each range briefly instead of reading out twenty packs."""
        parts = []
        for key in ("coconut_oil", "edible_oil", "foods", "personal_care"):
            keep = next(rule for name, _, rule in CATEGORIES if name == key)
            names = list(dict.fromkeys(product.name for product in self.stocked(keep)))
            if names:
                parts.append(self.reply("range_line", range=range_name(self.locale, key),
                                        items=join_all(self.locale, names[:3])))
        if not parts:
            return self.reply("browse_empty")
        return self.reply("browse_overview", ranges="; ".join(parts))

    def in_demand(self, utterance):
        category, keep = category_of(normalize(utterance))
        products = self.catalogue.popular(self.retailer.distributor, self.stock, keep=keep or (lambda product: True))
        if not products:
            return self.reply("no_recommendation")
        self.state["pending"] = {"kind": "product", "choices": [p.sku for p in products], "previous": asdict(Edit()),
                                 "catalogue_intent": "discover"}
        self.state["offer"] = None
        items = join_all(self.locale, [self.label(product.sku) for product in products])
        if category:
            return self.reply("demand_range", range=range_name(self.locale, category), items=items)
        return self.reply("demand", items=items)

    def catalogue_answer(self, turn):
        if turn.edits:
            edit = turn.edits[0]
            candidates = self.resolve(edit, prefer_current=False)
            if not candidates and edit.product:
                return self.pack_missing(edit)
            if len(candidates) > 1 and turn.intent in {"quote", "discover"}:
                return self.answer_for_packs(candidates[:5], turn.intent)
            if len(candidates) != 1:
                return self.ask_pack(candidates, edit, catalogue_intent=turn.intent)
            if (self.state["pending"] or {}).get("catalogue_intent"):
                self.state["pending"] = None
            product = candidates[0]
        elif turn.intent == "recommend":
            candidates = self.catalogue.reorder_candidates(self.retailer, self.stock, self.started_at.date(), self.purchases)
            product = self.catalogue.products[candidates[0].sku] if candidates else None
        else:
            if turn.intent == "discover":
                return self.browse_stock("")
            sku = self.state["focus"]
            product = self.catalogue.products[sku] if sku else None
        if not product:
            return self.reply("no_recommendation")
        self.state["focus"] = product.sku
        available = self.stock[product.sku]
        if turn.intent == "quote":
            if available >= product.minimum:
                self.state["offer"] = {"kind": "lookup", "sku": product.sku, "quantity": None}
            return self.reply("price", product=self.label(product.sku), price=rupees(product.price),
                              mrp=rupees(product.mrp), available=available)
        if available < product.minimum:
            return self.unavailable(product.sku)
        if turn.intent == "recommend" and product.sku in self.purchases:
            purchase = self.purchases[product.sku]
            quantity = min(max(purchase.last_quantity, product.minimum), available)
            self.state["offer"] = {"kind": "replenishment", "sku": product.sku, "quantity": quantity}
            return self.prior_offer(product.sku, purchase.last_quantity, quantity)
        self.state["pending"] = {"kind": "quantity", "sku": product.sku}
        return self.reply("catalogue", product=self.label(product.sku), unit=spoken_unit(self.locale, product),
                          available=available)

    def answer_for_packs(self, candidates, intent):
        """Answer a price or availability question for every matching pack, then ask which one."""
        if intent == "quote":
            items = join_all(self.locale, (self.reply("price_item", product=self.label(p.sku), price=rupees(p.price))
                                           for p in candidates))
            reply = self.reply("price_options", items=items)
        else:
            items = join_all(self.locale, (
                self.reply("availability_item", product=self.label(p.sku), available=self.stock[p.sku],
                           unit=spoken_unit(self.locale, p))
                if self.stock[p.sku] >= p.minimum else self.reply("availability_out", product=self.label(p.sku))
                for p in candidates
            ))
            reply = self.reply("availability_options", items=items)
        stocked = [p.sku for p in candidates if self.stock[p.sku] >= p.minimum] or [p.sku for p in candidates]
        # Keep the question's purpose, so naming one pack answers it for that pack.
        self.state["pending"] = {"kind": "product", "choices": stocked, "previous": asdict(Edit()),
                                 "catalogue_intent": intent}
        return reply

    def larger_pack(self, edits):
        sku = self.state["focus"]
        if edits:
            choices = self.resolve(edits[0])
            if len(choices) != 1:
                return self.ask_pack(choices, edits[0], catalogue_intent="larger_pack")
            sku = choices[0].sku
            self.state["pending"] = None
        if not sku:
            return self.reply("clarify")
        current = self.catalogue.products[sku]
        conversions = {"ml": ("volume", 1), "litre": ("volume", 1000), "g": ("weight", 1), "kg": ("weight", 1000)}

        def pack_measure(product):
            value, unit = product.pack.split()
            family, multiple = conversions[unit]
            return family, int(value) * multiple

        family, size = pack_measure(current)
        candidates = [
            (pack_measure(product)[1], product) for product in self.catalogue.products.values()
            if product.name == current.name and self.stock[product.sku] >= product.minimum
            and pack_measure(product)[0] == family and pack_measure(product)[1] > size
        ]
        if not candidates:
            return self.reply("no_larger")
        _, product = min(candidates, key=lambda candidate: (candidate[0], candidate[1].sku))
        self.state["offer"] = {"kind": "alternative", "sku": product.sku, "quantity": None}
        return self.reply("alternative", product=self.label(product.sku), price=rupees(product.price))

    def unavailable(self, sku):
        requested = self.catalogue.products[sku]
        alternatives = sorted(
            (p for p in self.catalogue.products.values() if p.sku != sku and p.name == requested.name
             and self.stock[p.sku] >= p.minimum),
            key=lambda p: (p.price, p.sku),
        )
        reply = self.reply("out", product=self.label(sku))
        if alternatives:
            product = alternatives[0]
            self.state["offer"] = {"kind": "alternative", "sku": product.sku, "quantity": None}
            return reply + " " + self.reply("alternative", product=self.label(product.sku), price=rupees(product.price))
        self.state["pending"] = None
        return reply + " " + (self.readback() if self.basket else self.reply("needs"))

    def apply_quantity(self, sku, quantity, unit, operation, *, alternatives=()):
        product = self.catalogue.products[sku]
        self.state["focus"] = sku
        self.state["pending"] = {"kind": "quantity", "sku": sku}
        if operation == "remove":
            if sku in self.basket:
                del self.basket[sku]
                self.refresh_draft()
            self.state["pending"] = None
            return None
        if unit == "box":
            return self.reply("box")
        if unit == "litre":
            if not product.pack.endswith(" litre"):
                return self.reply("quantity", product=self.label(sku))
            pack_litres = int(product.pack.split()[0])
            if quantity is None or quantity <= 0 or quantity % pack_litres:
                return self.reply("quantity", product=self.label(sku))
            quantity //= pack_litres
        if unit == "unclear" and len(alternatives) == 1 and operation == "set":
            # "50 piece ... also 50 piece" for one pack repeats the same count rather than conflicting.
            quantity, unit = alternatives[0], "pack"
        if quantity is None or quantity <= 0:
            if unit == "unclear":
                if 2 <= len(alternatives) <= 3:
                    counts = ", ".join(map(str, alternatives))
                    return self.reply("quantity_conflict", product=self.label(sku), counts=counts)
                return self.reply("quantity_clarify", product=self.label(sku))
            return self.reply("quantity", product=self.label(sku))
        if operation == "add":
            quantity += self.basket.get(sku, 0)
        if quantity < product.minimum:
            return self.reply("quantity", product=self.label(sku))
        available = self.stock[sku]
        if available == 0:
            return self.unavailable(sku)
        if quantity > available:
            self.state["pending"] = {"kind": "stock", "sku": sku}
            return self.reply("too_many", available=available, product=self.label(sku), unit=spoken_unit(self.locale, product))
        budget = self.state.get("budget_paise")
        if budget is not None:
            current = self.total
            projected = current + product.price * (quantity - self.basket.get(sku, 0))
            if projected > budget and projected > current:
                return self.budget_reply(projected)
        if self.basket.get(sku) != quantity:
            self.basket[sku] = quantity
            self.refresh_draft()
        self.state["pending"] = None
        return None

    def edit_order(self, edits):
        """Apply each line the retailer gave. Stop at the first line that needs a question, keep the rest
        queued with their quantities, and continue with them once that question is answered."""
        if self.state.get("commercial_hold"):
            return self.reply("condition_hold")
        if self.state.get("budget_pending"):
            return self.reply("budget_ask")
        self.state["offer"] = None
        work = list(edits)
        before = dict(self.basket)
        added, resolved = [], set()
        while work:
            edit = work.pop(0)
            issue = self.apply_edit(edit)
            if issue:
                self.state["queued"] = [asdict(item) for item in work] + self.state.get("queued", [])
                return self.added_prefix(added) + issue
            if edit.operation != "remove" and self.state["focus"]:
                resolved.add(self.state["focus"])
                changed = before.get(self.state["focus"]) != self.basket.get(self.state["focus"])
                if changed and self.state["focus"] not in added:
                    added.append(self.state["focus"])
            paired = self.state.get("paired_order", [])
            if paired:
                paired = [group for group in paired if not resolved.intersection(
                    product.sku for product in match_products(self.catalogue, group["product"])[0])]
                self.state["paired_order"] = paired
                # A remaining Parachute line that names one exact pack needs no question.
                if not work and paired and len(match_products(self.catalogue, paired[0]["product"])[0]) == 1:
                    group = paired[0]
                    work.append(Edit(group["product"], group["quantity"], group["unit"]))
            if not work and self.state.get("queued"):
                item = self.state["queued"].pop(0)
                work.append(Edit(item["product"], item["quantity"], item["unit"], item["operation"],
                                 tuple(item.get("alternatives", ()))))
        if self.state.get("paired_order"):
            return self.added_prefix(added) + self.choose_paired_pack()
        self.state["checkout_hold"] = False
        reply = self.next_after_edit()
        if len(added) > 1 and not self.state["summary"]:
            reply = self.added_prefix(added) + reply
        return reply

    def answer_followup(self, question):
        from .interpret import rule_turn
        asked = rule_turn(question, self.state, self.catalogue)
        if asked.intent not in ANSWERABLE:
            return ""
        return self.handle(asked, question)

    def pack_missing(self, edit):
        """"Saffola Gold 500 ml" does not exist: name the packs it does come in and keep the quantity."""
        family = match_products(self.catalogue, SIZE_RE.sub(" ", alias_text(edit.product)))[0]
        pending = self.state["pending"] or {}
        if not family and pending.get("kind") == "product" and pending.get("choices"):
            # "500 ml के 10" while choosing a Saffola Gold pack still refers to Saffola Gold.
            family = [self.catalogue.products[sku] for sku in pending["choices"]]
            previous = pending.get("previous") or {}
            if edit.quantity is None and previous.get("quantity"):
                edit = Edit(edit.product, previous["quantity"], previous.get("unit", "pack"))
        if not family:
            return self.ask_pack([], edit)
        names = list(dict.fromkeys(product.name for product in family))
        stocked = [product for product in family if self.stock.get(product.sku, 0) >= product.minimum] or family
        sizes = [canonical_size(match) for match in SIZE_RE.finditer(alias_text(edit.product))]
        asked = sizes[0] if sizes else ""
        self.state["pending"] = {"kind": "product", "choices": [product.sku for product in stocked],
                                 "previous": asdict(edit), "catalogue_intent": None}
        if asked and len(names) == 1:
            unit = asked.split()[1]
            asked = asked.split()[0] + " " + {"hi-IN": {"ml": "मिलीलीटर", "litre": "लीटर", "g": "ग्राम", "kg": "किलो"}}.get(
                self.locale, {}).get(unit, unit)
            if len(stocked) == 1:
                # Only one real pack: offer it with the quantity already given, so "हाँ" settles it.
                only = stocked[0]
                self.state["pending"] = None
                self.state["focus"] = only.sku
                self.state["offer"] = {"kind": "alternative", "sku": only.sku, "quantity": edit.quantity}
                if edit.quantity:
                    return self.reply("pack_missing_one", product=names[0], size=asked, option=spoken_pack(self.locale, only),
                                      quantity=edit.quantity, unit=spoken_unit(self.locale, only))
                return self.reply("pack_missing_pick", product=names[0], size=asked, option=spoken_pack(self.locale, only))
            return self.reply("pack_missing", product=names[0], size=asked,
                              options=choice_list(self.locale, stocked[:4]))
        return self.reply("choose", options=choice_list(self.locale, stocked[:4]))

    def added_prefix(self, skus):
        lines = [self.reply("line", product=self.label(sku), quantity=self.basket[sku],
                            unit=spoken_unit(self.locale, self.catalogue.products[sku]))
                 for sku in skus if sku in self.basket]
        return self.reply("lines_added", items=join_all(self.locale, lines)) + " " if lines else ""

    def apply_edit(self, edit):
        candidates = self.resolve(edit)
        pending = self.state["pending"] or {}
        if edit.operation == "remove" and edit.product:
            # Removing can only refer to something already in the order.
            candidates = [product for product in candidates if product.sku in self.basket]
            if not candidates:
                self.state["pending"] = None
                return self.reply("draft_missing_short") + " " + self.resume()
        if len(candidates) != 1:
            if not edit.product and self.state.get("paired_order"):
                if pending.get("kind") == "product" and edit.quantity and edit.unit == "pack" and edit.operation == "set":
                    pending["previous"] = asdict(edit)
                return self.pending_question()
            if edit.unit == "box" and not candidates:
                return self.reply("box")
            if not candidates and edit.product:
                return self.pack_missing(edit)
            if (not edit.product and edit.quantity and len(candidates) > 1
                    and {product.sku for product in candidates} <= set(self.basket)):
                self.ask_pack(candidates, edit)
                return self.reply("which_line", quantity=edit.quantity,
                                  options=choice_list(self.locale, candidates))
            return self.ask_pack(candidates, edit)
        product = candidates[0]
        quantity, unit, operation = edit.quantity, edit.unit, edit.operation
        in_pair = any(match_products(self.catalogue, group["product"], (product.sku,))[0]
                      for group in self.state.get("paired_order", []))
        previous = pending.get("previous") or {}
        if quantity is None and unit == "pack" and (
            product.sku in pending.get("choices", ()) or (in_pair and previous.get("quantity"))
        ):
            quantity, unit, operation = previous["quantity"], previous["unit"], previous["operation"]
        if edit.product and quantity is None and unit == "pack" and operation == "set":
            for group in self.state.get("paired_order", []):
                if match_products(self.catalogue, group["product"], (product.sku,))[0]:
                    quantity, unit = group["quantity"], group["unit"]
                    break
        issue = self.apply_quantity(product.sku, quantity, unit, operation, alternatives=edit.alternatives)
        waiting = self.state["pending"] or {}
        if waiting.get("sku") == product.sku and waiting.get("kind") in {"quantity", "stock"}:
            if edit.product:
                named, _ = match_products(self.catalogue, edit.product)
                waiting["retailer_named_pack"] = len(named) == 1 and named[0].sku == product.sku
            elif pending.get("sku") == product.sku and pending.get("retailer_named_pack"):
                waiting["retailer_named_pack"] = True
        return issue
