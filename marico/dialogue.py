"""Call flow and retail policy. These rules own all transactional actions."""

from dataclasses import asdict, replace
from datetime import datetime, time, timedelta
from functools import cached_property
import re
from uuid import uuid4

from .catalogue import IST, LANGUAGES, rupees
from .interpret import ORDER_CONFIRMATIONS, any_phrase, match_products, normalize, parse_number
from .prompts import pretty_invoice, say, spoken_product, spoken_unit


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
    tomorrow = any_phrase(normalized, ("tomorrow", "कल", "நாளை"))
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
        self.state.update(phase="closed", outcome=outcome, summary=None, offer=None, pending=None)
        if outcome != "order_captured":
            self.basket.clear()
        return outcome

    def greeting(self):
        self.state["phase"] = "verify"
        return self.reply("verify", store=self.retailer.name)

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
                    return self.reply("prior", product=self.label(product.sku), last=last, quantity=quantity)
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
            text, ("after", "at", "tomorrow", "am", "pm", "baje", "बजे", "कल", "மணிக்கு", "நாளை"),
        ) or ":" in text
        due = callback_time(utterance, self.started_at) if pending or supplied_time else None
        if due is None:
            self.state["pending"] = {"kind": "callback"}
            return self.reply("busy")
        self.store.followup(self.db, self.call["id"], self.retailer, "callback", "Retailer requested callback", due)
        self.close("callback_queued")
        return self.reply("callback", when=due.strftime("%d %b, %H:%M"))

    def handle(self, turn, utterance):
        previous_summary = self.state["summary"]
        self.state["locale"] = turn.locale or self.locale
        intent = turn.intent
        if intent != "affirm":
            self.state["summary"] = None
        if intent not in {"affirm", "decline"}:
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
        if self.state["phase"] == "verify":
            if intent in {"affirm", "identity"}:
                self.state["verified"] = True
                self.state["phase"] = "permission"
                if self.state["needs_language"]:
                    return self.reply("language_offer", language=self.retailer.language)
                return self.reply("permission")
            return self.reply("verify_again", store=self.retailer.name)
        if self.state["phase"] == "permission":
            if intent == "decline":
                self.close("declined")
                return self.reply("close")
            if self.state["needs_language"] and not turn.explicit_language and intent != "language":
                return self.reply("language_offer", language=self.retailer.language)
            self.state["needs_language"] = False
            if intent == "language":
                return self.reply("language") + " " + self.reply("permission")
            if intent in {"affirm", "recommend", "edit", "discover", "quote", "budget", "shelf_stock",
                          "conditional_order", "product_information", "service_question", "margin_question",
                          "message_question", "repeat_line", "discount"}:
                self.state["phase"] = "shop"
                if intent == "affirm":
                    return self.reply("needs")
            else:
                return self.reply("permission_again")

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
            self.close("declined")
            return self.reply("close")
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
            if pending.get("kind") in {"product", "quantity", "stock"}:
                return self.reply("clarify")
            return self.readback()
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
        if intent in {"unknown", "unclear"}:
            self.state["misunderstandings"] += 1
            if intent == "unknown" or self.state["misunderstandings"] >= 2:
                self.state["pending"] = {"kind": "human_offer"}
                return self.reply("unknown")
            return self.reply("clarify")
        self.state["misunderstandings"] = 0
        if intent in {"quote", "discover", "recommend"}:
            return self.catalogue_answer(turn)
        if intent == "edit":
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
            return self.reply("too_many", product=self.label(sku), available=self.stock.get(sku, 0))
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
        if self.basket and not pending:
            if normalize(utterance) in ORDER_CONFIRMATIONS:
                return self.approve_order(summary)
            return self.readback()
        if pending:
            return self.reply("clarify")
        return self.reply("needs")

    def resolve(self, edit):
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
            if edit.unit == "litre" and len(candidates) > 1 and not restriction:
                one_litre = [product for product in candidates if product.sku == "P006"]
                if one_litre and {product.sku for product in candidates} == {"P006", "P007"}:
                    if self.stock.get("P006", 0) >= (edit.quantity or 1):
                        candidates = one_litre
            return candidates
        sku = pending.get("sku") or focus
        if not pending.get("sku") and len(self.basket) > 1:
            return [self.catalogue.products[sku] for sku in self.basket]
        return [self.catalogue.products[sku]] if sku else []

    def ask_pack(self, candidates, edit, *, catalogue_intent=None):
        self.state["pending"] = {
            "kind": "product", "choices": [p.sku for p in candidates], "previous": asdict(edit),
            "catalogue_intent": catalogue_intent,
        }
        if not candidates:
            return self.reply("clarify")
        # More than four nearly identical options are difficult to follow by ear.
        shortlist = [self.label(product.sku) for product in candidates[:4]]
        return self.reply("choose", options=". ".join(shortlist))

    def catalogue_answer(self, turn):
        if turn.edits:
            edit = turn.edits[0]
            candidates = self.resolve(edit)
            if len(candidates) != 1:
                return self.ask_pack(candidates, edit, catalogue_intent=turn.intent)
            if (self.state["pending"] or {}).get("catalogue_intent"):
                self.state["pending"] = None
            product = candidates[0]
        elif turn.intent == "recommend":
            candidates = self.catalogue.reorder_candidates(self.retailer, self.stock, self.started_at.date(), self.purchases)
            product = self.catalogue.products[candidates[0].sku] if candidates else None
        else:
            sku = self.state["focus"]
            product = self.catalogue.products[sku] if sku else None
        if not product:
            return self.reply("no_recommendation")
        self.state["focus"] = product.sku
        available = self.stock[product.sku]
        if turn.intent == "quote":
            return self.reply("price", product=self.label(product.sku), price=rupees(product.price),
                              mrp=rupees(product.mrp), available=available)
        if available < product.minimum:
            return self.unavailable(product.sku)
        if turn.intent == "recommend" and product.sku in self.purchases:
            purchase = self.purchases[product.sku]
            quantity = min(max(purchase.last_quantity, product.minimum), available)
            self.state["offer"] = {"kind": "replenishment", "sku": product.sku, "quantity": quantity}
            return self.reply("prior", product=self.label(product.sku), last=purchase.last_quantity, quantity=quantity)
        return self.reply("catalogue", product=self.label(product.sku), unit=spoken_unit(self.locale, product),
                          available=available)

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

    def apply_quantity(self, sku, quantity, unit, operation):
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
        if quantity is None or quantity <= 0:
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
            return self.reply("too_many", available=available, product=self.label(sku))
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
        if self.state.get("commercial_hold"):
            return self.reply("condition_hold")
        if self.state.get("budget_pending"):
            return self.reply("budget_ask")
        self.state["offer"] = None
        previous = {**self.state, "basket": self.basket.copy()} if len(edits) > 1 else None
        for edit in edits:
            issue = self.apply_edit(edit)
            if issue:
                if previous is not None:
                    self.state.update(previous, checkout_hold=bool(previous["basket"]), pending=None, focus=None)
                    self.basket = self.state["basket"]
                    return self.reply("split_order")
                return issue
        self.state["checkout_hold"] = False
        return self.next_after_edit()

    def apply_edit(self, edit):
        candidates = self.resolve(edit)
        if edit.unit == "box":
            self.state["pending"] = {"kind": "quantity", "sku": candidates[0].sku if len(candidates) == 1 else None}
            self.state["focus"] = self.state["pending"]["sku"]
            return self.reply("box")
        if len(candidates) != 1:
            return self.ask_pack(candidates, edit)
        product = candidates[0]
        quantity, unit, operation = edit.quantity, edit.unit, edit.operation
        pending = self.state["pending"] or {}
        if product.sku in pending.get("choices", ()) and quantity is None and unit == "pack":
            old = pending["previous"]
            quantity, unit, operation = old["quantity"], old["unit"], old["operation"]
        return self.apply_quantity(product.sku, quantity, unit, operation)
