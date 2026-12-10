"""Exercise the 19 workbook cases and transaction boundaries through the HTTP API."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from uuid import uuid4

from marico import DEFAULT_BOOK, create_app


class CallHarness:
    def __init__(self, client, rid, at="15:30", *, mode="text", locale="hi-IN", shop=True):
        self.client = client
        contact = "TEST-" + rid[1:].zfill(4)
        response = self.client.post("/api/calls", json={
            "contact_id": contact, "mode": mode, "at": f"2026-11-20T{at}",
        })
        assert response.status_code == 201, response.get_json()
        self.call = response.get_json()
        self.path = "/api/calls/" + self.call["id"]
        self.call = self.client.post(self.path + "/answer").get_json()
        if shop:
            yes = {"en-IN": "Yes", "hi-IN": "Haan ji", "ta-IN": "ஆம்"}[locale]
            self.say(yes)
            self.say(yes)
            assert self.call["phase"] == "shop", self.call

    def send(self, text, *, request_id=None, version=None, low_confidence=False):
        return self.client.post(self.path + "/turns", json={
            "request_id": request_id or uuid4().hex,
            "version": self.call["version"] if version is None else version,
            "text": text, "low_confidence": low_confidence,
        })

    def say(self, text, *, low_confidence=False):
        response = self.send(text, low_confidence=low_confidence)
        assert response.status_code == 200, response.get_json()
        self.call = response.get_json()
        return self.reply

    @property
    def reply(self):
        return self.call["transcript"][-1]["text"]

    @property
    def basket(self):
        return {line["sku"]: line["quantity"] for line in self.call["lines"]}

    def acknowledge(self, channel="read", token=None):
        response = self.client.post(self.path + "/readback", json={
            "token": token or self.call["readback"]["token"], "channel": channel,
        })
        if response.status_code == 200:
            self.call = response.get_json()
        return response

    def checkout(self, answer="Yes, place the order"):
        assert self.acknowledge().status_code == 200
        self.say(answer)
        return self.call["order"]


class CampaignTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        lifetime = TemporaryDirectory()
        cls.addClassCleanup(lifetime.cleanup)
        cls.temp = Path(lifetime.name)

    def setUp(self):
        self.app = create_app(database=self.temp / (self._testMethodName + ".sqlite3"))
        self.client = self.app.test_client()
        self.campaign = self.app.extensions["campaign"]

    def call(self, rid="R003", at="15:30", **other):
        return CallHarness(self.client, rid, at, **other)

    def confirmed_count(self, value):
        with self.campaign.store.connection() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM orders").fetchone()[0], value)

    def stock(self, distributor, sku):
        with self.campaign.store.connection() as db:
            return self.campaign.store.stock(db, distributor)[sku]

    def test_cs01_workbook_order_and_confirmed_receipt(self):
        call = self.call()
        self.assertIn("6", call.say("Parachute 500 ml ka stock kam hai"))
        self.assertIn("Livon", call.say("500 ml ke ek darjan de dijiye"))
        call.say("Haan ji")
        call.say("Actually, make the Parachute 500 ml 15 pieces")
        self.assertEqual(call.basket, {"P001": 15, "P013": 2})
        self.assertEqual(call.call["locale"], "en-IN")
        self.assertIn("2808", call.reply)
        self.confirmed_count(0)
        order = call.checkout()
        self.assertEqual(order["order_value_inr"], 2808)
        self.assertEqual(order["distributor_id"], "D001")
        self.assertEqual(self.stock("D001", "P001"), 119)
        self.assertEqual(self.stock("D001", "P013"), 47)
        receipt = self.client.get(call.path + "/order?download=1")
        self.assertIn("attachment", receipt.headers["Content-Disposition"])
        self.assertEqual(receipt.get_json(), order)
        self.confirmed_count(1)

    def test_negation_and_mixed_price_question_never_add_an_item(self):
        call = self.call()
        call.say("Please don't send 10 Parachute 500 ml")
        self.assertEqual(call.basket, {})
        call.say("I don't want 10 Parachute 500 ml")
        self.assertEqual(call.basket, {})
        call.say("Parachute 500 ml के 10 मत भेजो")
        self.assertEqual(call.basket, {})
        call.say("Please send −10 Parachute 500 ml")
        self.assertEqual(call.basket, {})
        self.assertIn("176", call.say("Can you send 10 Parachute 500 ml? What is the price?"))
        self.assertEqual(call.basket, {})
        self.confirmed_count(0)

    def test_stock_and_commercial_questions_do_not_change_a_basket(self):
        call = self.call()
        for statement in (
            "I still have fifteen Parachute Coconut Oil 500 ml bottles",
            "Would ten Parachute 500 ml be enough for a week?",
            "What margin do I make on Parachute 500 ml?",
            "Is Saffola Gold suitable for a customer with a peanut allergy?",
            "Can you send me the price list on WhatsApp?",
        ):
            with self.subTest(statement=statement):
                call.say(statement)
                self.assertEqual(call.basket, {})
                self.assertIsNone(call.call["readback"])
        self.confirmed_count(0)

    def test_named_pack_and_count_answers_the_needs_question(self):
        # A retailer answering "what are you low on?" with a product and count is placing a draft line.
        # Nothing is ordered until the read-back is heard and confirmed.
        call = self.call()
        call.say("Parachute 500 ml 15 pieces")
        self.assertEqual(call.basket, {"P001": 15})
        self.assertIsNone(call.call["order"])

    def test_conditional_order_stays_on_hold_until_condition_is_withdrawn(self):
        call = self.call()
        call.say("Please send 5 Parachute 500 ml")
        call.say("No thanks")
        call.acknowledge()
        self.assertIn("paused", call.say("Send 10 Parachute 500 ml if you can deliver tomorrow"))
        self.assertEqual(call.basket, {"P001": 5})
        self.assertIsNone(call.call["readback"])
        call.say("Please send 10 Parachute 500 ml")
        call.say("Read it back")
        call.say("Parachute 500 ml, same quantity as last time")
        call.say("Yes")
        self.assertEqual(call.basket, {"P001": 5})
        self.assertIsNone(call.call["readback"])
        self.confirmed_count(0)
        call.say("Continue without that condition")
        call.say("Please send 10 Parachute 500 ml")
        self.assertEqual(call.checkout()["order_value_inr"], 1760)

    def test_condition_is_preserved_in_the_referral(self):
        call = self.call()
        call.say("Send 10 Parachute 500 ml for delivery tomorrow")
        self.assertIn("paused", call.say("Yes, place the order"))
        self.assertEqual(call.call["tasks"], [])
        call.say("What is the price of Parachute 500 ml?")
        call.say("Let me speak to a human")
        self.assertEqual(call.call["outcome"], "escalated")
        self.assertIn("delivery tomorrow", call.call["tasks"][0]["detail"])
        self.confirmed_count(0)

    def test_budget_invalidates_readback_and_requires_reduction(self):
        call = self.call()
        call.say("Please send 5 Parachute 500 ml")
        call.say("No thanks")
        call.acknowledge()
        call.say("Keep my total under 880 rupees")
        self.assertIsNone(call.call["readback"])
        reply = call.say("I can spend at most 700 rupees")
        self.assertIn("880", reply)
        self.assertIn("700", reply)
        self.assertEqual(call.basket, {"P001": 5})
        call.say("Yes, place the order")
        self.assertIsNone(call.call["readback"])
        self.confirmed_count(0)
        call.say("Make that 3")
        self.assertEqual(call.checkout()["order_value_inr"], 528)

    def test_budget_clarification_blocks_an_over_budget_edit(self):
        call = self.call()
        call.say("I have a budget of 1k rupees")
        call.say("Please send 8 Parachute 500 ml")
        self.assertEqual(call.basket, {})
        call.say("1,000")
        call.say("Please send 6 Parachute 500 ml")
        self.assertEqual(call.basket, {})
        call.say("Please send 5 Parachute 500 ml")
        self.assertEqual(call.basket, {"P001": 5})
        self.assertEqual(call.checkout()["order_value_inr"], 880)

    def test_repeat_one_product_requires_agreement(self):
        call = self.call()
        call.say("Send me the same order as last time")
        self.assertEqual(call.basket, {})
        self.assertIn("6", call.say("Parachute 500 ml, same quantity as last time"))
        self.assertEqual(call.basket, {})
        call.say("Yes")
        self.assertEqual(call.basket, {"P001": 6})
        self.assertEqual(call.checkout()["order_value_inr"], 1056)

    def test_partial_delivery_complaint_and_channel_optout(self):
        call = self.call()
        call.say("Two bottles were missing from my last delivery")
        self.assertEqual(call.call["outcome"], "escalated")
        self.assertIn("Two bottles were missing", call.call["tasks"][0]["detail"])
        other = self.call("R064", "10:30")
        other.say("Please send 5 Parachute 500 ml")
        other.say("No thanks")
        prior = other.checkout()
        later = self.client.post("/api/calls", json={
            "contact_id": "TEST-0064", "mode": "text", "at": "2027-01-20T10:30"
        }).get_json()
        path = "/api/calls/" + later["id"]
        later = self.client.post(path + "/answer").get_json()
        result = self.client.post(path + "/turns", json={
            "request_id": uuid4().hex, "version": later["version"],
            "text": "Stop sales calls, but keep my existing confirmed order",
        }).get_json()
        self.assertEqual(result["outcome"], "suppressed")
        self.assertEqual(self.client.get(other.path + "/order").get_json(), prior)
        self.confirmed_count(1)

    def test_confirmation_question_and_summary_approval_are_not_order_consent(self):
        call = self.call()
        call.say("Please send 10 Parachute 500 ml")
        call.say("No thanks")
        for question in ("Confirm the order?", "That's correct"):
            call.acknowledge()
            call.say(question)
            self.assertIsNotNone(call.call["readback"])
            self.confirmed_count(0)
        self.assertEqual(call.checkout()["order_value_inr"], 1760)

    def test_mixed_resolution_applies_clear_lines_and_asks_about_the_rest(self):
        # Clear lines are kept, the ambiguous one is asked about with its quantity remembered, and queued
        # lines follow. Nothing is ordered before a fresh read-back.
        call = self.call()
        call.say("Please send 5 Parachute 500 ml")
        call.say("No thanks")
        reply = call.say("Please send 10 Parachute 500 ml and 5 Saffola Gold and 5 Livon Serum 50 ml")
        self.assertIn("Saffola Gold 1 litre or 5 litre", reply)
        self.assertEqual(call.basket, {"P001": 10})
        self.assertIsNone(call.call["readback"])
        call.say("1 litre")
        self.assertEqual(call.basket, {"P001": 10, "P006": 5, "P013": 5})
        self.assertIsNotNone(call.call["readback"])
        self.confirmed_count(0)

    def test_unnamed_correction_with_two_lines_asks_which_item(self):
        call = self.call()
        call.say("Please send 5 Parachute 500 ml")
        call.say("Yes")
        call.say("Make that 15")
        self.assertEqual(call.basket, {"P001": 5, "P013": 2})
        self.assertIsNone(call.call["readback"])
        call.say("Parachute 500 ml")
        self.assertEqual(call.basket, {"P001": 15, "P013": 2})

    def test_draft_quantity_correction_does_not_become_delivery_complaint(self):
        call = self.call()
        call.say("Please send 10 Parachute 500 ml")
        call.say("No thanks")
        call.say("That's the wrong quantity, make it 15")
        self.assertEqual(call.basket, {"P001": 15})
        self.assertEqual(call.call["tasks"], [])

    def test_pack_clarification_retains_price_question(self):
        call = self.call()
        call.say("What is the price of Saffola Gold?")
        reply = call.say("1 litre")
        self.assertIn("168", reply)
        self.assertEqual(call.basket, {})

    def test_refusing_substitution_preserves_existing_basket(self):
        call = self.call("R064", "10:30")
        call.say("Please send 5 Parachute 500 ml")
        call.say("No thanks")
        call.say("Please send 10 Parachute 200 ml")
        call.say("No thanks")
        self.assertEqual(call.basket, {"P001": 5})
        self.assertEqual(call.checkout()["order_value_inr"], 880)

    def test_callback_requires_one_time_and_allows_one_attempt(self):
        call = self.call("R002", "17:05")
        call.say("Call me back at 6 or 7 PM")
        self.assertEqual(call.call["tasks"], [])
        call.say("6 PM")
        self.assertEqual(call.call["tasks"][0]["status"], "queued")
        data = {"contact_id": "TEST-0002", "mode": "text", "at": "2026-11-20T18:00"}
        attempt = self.client.post("/api/calls", json=data)
        self.assertEqual(attempt.status_code, 201)
        self.client.post("/api/calls/" + attempt.get_json()["id"] + "/hang-up")
        self.assertEqual(self.client.get(call.path).get_json()["tasks"][0]["status"], "missed")
        self.assertEqual(self.client.post("/api/calls", json=data).status_code, 409)

    def test_declining_a_callback_creates_no_task(self):
        call = self.call()
        call.say("I don't want a callback")
        self.assertEqual(call.call["outcome"], "declined")
        self.assertEqual(call.call["tasks"], [])

    def test_ended_rehearsal_can_start_again_without_resetting_cadence(self):
        call = CallHarness(self.client, "R003", shop=False)
        ended = self.client.post(call.path + "/hang-up").get_json()
        self.assertEqual(ended["status"], "hangup")
        info = {"contact_id": "TEST-0003", "mode": "text", "at": "2026-11-20T15:30"}
        self.assertEqual(self.client.post("/api/calls", json=info).get_json()["error"], "Recent contact")
        queue = self.client.get("/api/retailers", query_string={"at": info["at"]}).get_json()
        retailer = next(entry for entry in queue if entry["id"] == "R003")
        self.assertFalse(retailer["eligible"])
        self.assertEqual(retailer["retry_call_id"], ended["id"])
        retried = self.client.post("/api/calls", json={**info, "retry_of": ended["id"]})
        self.assertEqual(retried.status_code, 201, retried.get_json())
        fresh = retried.get_json()
        self.assertNotEqual(fresh["id"], ended["id"])
        self.assertEqual(fresh["status"], "ringing")
        self.assertEqual(fresh["lines"], [])
        self.assertEqual(self.client.get(call.path).get_json(), ended)
        self.assertEqual(self.client.post("/api/calls", json={**info, "retry_of": ended["id"]}).status_code, 409)
        missed = self.client.post("/api/calls/" + fresh["id"] + "/hang-up").get_json()
        self.assertEqual(missed["status"], "no_answer")
        self.assertEqual(self.client.post("/api/calls", json={**info, "retry_of": missed["id"]}).status_code, 409)

    def test_retry_returns_current_state_with_compact_storage(self):
        call = self.call()
        request_id, version = uuid4().hex, call.call["version"]
        response = call.send("Please send 10 Parachute 500 ml", request_id=request_id, version=version)
        call.call = response.get_json()
        call.say("No thanks")
        call.say("Make that 15")
        resent = call.send("Please send 10 Parachute 500 ml", request_id=request_id, version=version)
        self.assertEqual(resent.get_json(), call.call)
        self.assertEqual(call.basket, {"P001": 15})
        with self.campaign.store.connection() as db:
            size = db.execute("SELECT length(result) FROM turns WHERE request_id = ?", (request_id,)).fetchone()[0]
        self.assertLess(size, 32)

    def test_loopback_host_and_browser_origin_are_enforced(self):
        self.assertEqual(self.client.get("/api/config", base_url="http://example.invalid").status_code, 400)
        denied = self.client.get("/api/config", headers={"Origin": "https://example.invalid"})
        self.assertEqual(denied.status_code, 403)
        valid = self.client.get("/api/config", headers={"Origin": "http://localhost", "Sec-Fetch-Site": "same-origin"})
        self.assertEqual(valid.status_code, 200)
        self.assertIn("frame-ancestors 'none'", valid.headers["Content-Security-Policy"])

    def test_database_stays_bound_to_its_workbook(self):
        imported = self.temp / "new-workbook.xlsx"
        imported.write_bytes(DEFAULT_BOOK.read_bytes() + b"\n")
        with self.assertRaisesRegex(ValueError, "different workbook"):
            create_app(workbook=imported, database=self.campaign.store.path)
        self.assertEqual(self.stock("D001", "P001"), 134)

    def test_cs02_busy_callback(self):
        call = self.call("R002", "17:05")
        call.say("I am busy, call back after 5 PM")
        self.assertEqual(call.call["outcome"], "callback_queued")
        self.assertEqual(call.call["tasks"][0]["due_at"], "2026-11-20T17:15:00+05:30")
        self.confirmed_count(0)
        self.assertEqual(self.client.post("/api/calls", json={
            "contact_id": "TEST-0002", "mode": "text", "at": "2026-11-20T17:10",
        }).status_code, 409)
        due = self.client.post("/api/calls", json={
            "contact_id": "TEST-0002", "mode": "text", "at": "2026-11-20T17:15",
        })
        self.assertEqual(due.status_code, 201)
        self.client.post("/api/calls/" + due.get_json()["id"] + "/answer")
        self.assertEqual(self.client.get(call.path).get_json()["tasks"][0]["status"], "answered")

    def test_cs03_zero_stock_and_explicit_alternative(self):
        call = self.call("R064", "10:30")
        reply = call.say("Please send 10 Parachute Coconut Oil 200 ml bottles")
        self.assertIn("out of stock", reply)
        self.assertIn("500 ml", reply)
        self.assertEqual(call.basket, {})
        call.say("Yes")
        self.assertEqual(call.basket, {})
        call.say("10 pieces")
        if not call.call["readback"]:
            call.say("No thanks")
        self.assertEqual(call.basket, {"P001": 10})
        order = call.checkout()
        self.assertEqual([line["sku"] for line in order["lines"]], ["P001"])
        self.assertEqual(self.stock("D007", "P002"), 0)

    def test_cs04_quantity_replacement(self):
        call = self.call("R064", "10:30")
        call.say("Send 10 Parachute 500 ml")
        call.say("Actually, make that 15")
        self.assertEqual(call.basket, {"P001": 15})
        self.assertEqual(call.checkout()["order_value_inr"], 2640)

    def test_cs05_hindi_to_english_keeps_draft(self):
        call = self.call()
        call.say("Parachute 500 ml ke das de dijiye")
        self.assertEqual(call.call["locale"], "hi-IN")
        call.say("Please switch to English and make that 15")
        self.assertEqual(call.call["locale"], "en-IN")
        self.assertEqual(call.basket, {"P001": 15})

    def test_cs06_delivery_complaint(self):
        call = self.call("R039", "12:30")
        call.say("Your last order arrived with the wrong quantity")
        self.assertEqual(call.call["outcome"], "escalated")
        self.assertEqual(len(call.call["tasks"]), 1)
        self.assertIn("Delivery complaint", call.call["tasks"][0]["detail"])
        self.confirmed_count(0)

    def test_cs07_boxes_are_not_converted(self):
        call = self.call("R064", "10:30")
        self.assertIn("box size", call.say("Please send two boxes of Parachute 500 ml"))
        self.assertEqual(call.basket, {})
        call.say("Ten pieces")
        self.assertEqual(call.basket, {"P001": 10})
        if not call.call["readback"]:
            call.say("No thanks")
        self.assertEqual(call.checkout()["lines"][0]["quantity"], 10)

    def test_cs08_discount_request_does_not_change_price(self):
        call = self.call()
        self.assertIn("billing price", call.say("Can I get an extra discount?"))
        reply = call.say("What is the price of Parachute 500 ml?")
        self.assertIn("176", reply)
        self.assertIn("220", reply)
        self.assertEqual(call.basket, {})
        self.confirmed_count(0)

    def test_cs09_declines(self):
        call = self.call()
        call.say("Not interested")
        self.assertEqual(call.call["outcome"], "declined")
        self.assertEqual(call.call["tasks"], [])
        self.confirmed_count(0)

    def test_cs10_explicit_human_request(self):
        call = self.call()
        call.say("Can I speak to a sales representative?")
        self.assertEqual(call.call["outcome"], "escalated")
        self.assertEqual(call.call["tasks"][0]["kind"], "human")
        self.confirmed_count(0)

    def test_cs11_vague_quantity(self):
        call = self.call()
        call.say("Parachute 500 ml ka stock kam hai")
        reply = call.say("Send a few more than last time")
        self.assertIn("how many", reply)  # An English turn gets an English reply.
        self.assertEqual(call.basket, {})
        self.confirmed_count(0)

    def test_cs12_brand_small_bottle_requires_clarification(self):
        call = self.call()
        self.assertIn("Which pack", call.say("Please send 5 Parachute small bottles"))
        self.assertEqual(call.basket, {})
        call.say("Parachute Coconut Oil 200 ml")
        self.assertEqual(call.basket, {"P002": 5})

    def test_cs13_excess_quantity(self):
        call = self.call("R064", "10:30")
        self.assertIn("26", call.say("Please send 50 Parachute 500 ml"))
        self.assertEqual(call.basket, {})
        call.say("Send 15 pieces")
        self.assertEqual(call.basket, {"P001": 15})
        if not call.call["readback"]:
            call.say("No thanks")
        self.assertEqual(call.checkout()["lines"][0]["quantity"], 15)

    def test_cs14_one_relevant_companion_and_graceful_refusal(self):
        call = self.call("R064", "10:30")
        reply = call.say("Please send 10 Parachute 500 ml")
        self.assertIn("Saffola Gold", reply)
        self.assertEqual(call.basket, {"P001": 10})
        call.say("No thanks")
        self.assertIn("Should I place", call.reply)
        self.assertEqual(call.checkout()["order_value_inr"], 1760)

    def test_cs15_wrong_contact_never_sees_history(self):
        call = self.call(shop=False)
        call.say("This is not Friends Provisions")
        self.assertEqual(call.call["outcome"], "wrong_contact")
        self.assertFalse(call.call["verified"])
        self.assertNotIn("last time", call.reply)
        self.assertEqual(call.basket, {})
        self.confirmed_count(0)

    def test_cs16_stop_calling_persists(self):
        call = self.call()
        call.say("Please do not call again")
        self.assertEqual(call.call["outcome"], "suppressed")
        blocked = self.client.post("/api/calls", json={
            "contact_id": "TEST-0003", "mode": "text", "at": "2026-12-20T15:30",
        })
        self.assertEqual(blocked.status_code, 409)
        self.assertEqual(blocked.get_json()["error"], "Do not call")
        self.confirmed_count(0)

    def test_cs17_correction_invalidates_old_summary(self):
        call = self.call("R064", "10:30")
        call.say("Please send 10 Parachute 500 ml")
        call.say("No thanks")
        self.assertEqual(call.acknowledge().status_code, 200)
        old = call.call["readback"]["token"]
        call.say("Yes, actually make that 15")
        self.assertEqual(call.basket, {"P001": 15})
        self.assertEqual(call.acknowledge(token=old).status_code, 409)
        self.confirmed_count(0)
        self.assertEqual(call.checkout()["lines"][0]["quantity"], 15)

    def test_cs18_unclear_transcription_never_confirms(self):
        call = self.call("R064", "10:30")
        call.say("Please send 10 Parachute 500 ml")
        call.say("No thanks")
        call.acknowledge()
        self.assertIn("again", call.say("Yes confirm", low_confidence=True))
        self.assertIsNone(call.call["readback"])
        self.confirmed_count(0)
        call.say("Read it back")
        call.acknowledge()
        call.say("हाजी")
        self.confirmed_count(0)

    def test_cs19_competitor_promotion_insight(self):
        call = self.call()
        call.say("We are stocked up because of a competitor promotion")
        self.assertEqual(call.call["outcome"], "insight_recorded")
        self.assertEqual(call.call["tasks"][0]["kind"], "insight")
        self.confirmed_count(0)

    def test_workbook_counts_initial_dnc_and_local_window(self):
        config = self.client.get("/api/config").get_json()
        self.assertEqual((config["retailer_count"], config["sku_count"], config["scenario_count"]), (100, 20, 19))
        self.assertEqual(len(self.campaign.catalogue.inventory), 200)
        list_at = self.client.get("/api/retailers?at=2026-11-20T10:00:00Z").get_json()
        self.assertTrue(next(row for row in list_at if row["id"] == "R003")["eligible"])
        blocked = self.client.post("/api/calls", json={"contact_id": "TEST-0001", "mode": "text"})
        self.assertEqual(blocked.status_code, 409)
        self.assertEqual(blocked.get_json()["error"], "Do not call")
        outside = self.client.post("/api/calls", json={
            "contact_id": "TEST-0003", "mode": "text", "at": "2026-11-20T14:59",
        })
        self.assertEqual(outside.status_code, 409)

    def test_declines_then_consent_to_callback(self):
        call = self.call("R002", "17:05")
        call.say("No order now, please call back after 6 PM")
        self.assertEqual(call.call["outcome"], "callback_queued")
        self.assertIn("18:15", call.call["tasks"][0]["due_at"])
        self.confirmed_count(0)

    def test_busy_without_callback_time_creates_no_task(self):
        call = self.call()
        call.say("I'm busy with twenty customers")
        self.assertEqual(call.call["tasks"], [])
        self.assertIn("time", call.reply)
        call.say("Tomorrow at six a.m.")
        self.assertEqual(call.call["tasks"], [])
        call.say("Tomorrow at 4 PM")
        self.assertIn("2026-11-21T16:00", call.call["tasks"][0]["due_at"])

    def test_tamil_greeting_and_native_quantity(self):
        call = self.call("R031", "12:30", locale="ta-IN")
        self.assertIn("வணக்கம்", call.call["transcript"][0]["text"])
        call.say("பாராசூட் 500 மிலி ஐந்து பேக் வேண்டும்")
        self.assertEqual(call.basket, {"P001": 5})
        self.assertEqual(call.call["locale"], "ta-IN")
        order = call.checkout("ஆம் உறுதி செய்யுங்கள்")
        self.assertEqual(order["order_value_inr"], 880)

    def test_volume_request_default_and_explicit_pack(self):
        call = self.call()
        call.say("Send 10 litres of Saffola Gold")
        self.assertEqual(call.basket, {"P006": 10})
        call.say("Remove Saffola Gold 1 litre")
        self.assertEqual(call.basket, {})
        call.say("Send 10 litres of Saffola Gold in 5 litre packs")
        self.assertEqual(call.basket, {"P007": 2})

    def test_safe_multiple_line_capture(self):
        call = self.call()
        call.say("Please send 12 Parachute 500 ml and 3 Parachute 200 ml")
        self.assertEqual(call.basket, {"P001": 12, "P002": 3})

    def test_larger_pack_quoted_before_any_change(self):
        call = self.call()
        call.say("What is the price of Parachute Coconut Oil 200 ml?")
        self.assertIn("500 ml", call.say("Can I get a larger pack?"))
        self.assertEqual(call.basket, {})
        call.say("Yes")
        self.assertEqual(call.basket, {})
        call.say("5 pieces")
        self.assertEqual(call.basket, {"P001": 5})

    def test_unknown_product_does_not_mutate_focused_line(self):
        call = self.call()
        call.say("What is the price of Parachute Coconut Oil 500 ml?")
        call.say("Please add five Maggi packets")
        self.assertEqual(call.basket, {})
        self.confirmed_count(0)

    def test_fractional_pack_count_requires_clarification(self):
        call = self.call()
        call.say("Please send nine and a half Parachute 500 ml bottles")
        self.assertEqual(call.basket, {})
        self.confirmed_count(0)

    def test_other_store_introduction_cannot_verify_the_contact(self):
        call = self.call(shop=False)
        call.say("Hello, this is Central Shop")
        self.assertEqual(call.call["phase"], "verify")
        self.assertFalse(call.call["verified"])

    def test_transcript_readback_required_and_commit_retry_idempotent(self):
        call = self.call("R064", "10:30")
        call.say("Please send 10 Parachute 500 ml")
        call.say("No thanks")
        call.say("Yes, place the order")
        self.confirmed_count(0)
        call.acknowledge()
        request_id = "same-confirmation-id"
        version = call.call["version"]
        first = call.send("Yes, place the order", request_id=request_id, version=version)
        second = call.send("Yes, place the order", request_id=request_id, version=version)
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.get_json()["order"], first.get_json()["order"])
        wrong = call.send("No thanks", request_id=request_id, version=version)
        self.assertEqual(wrong.status_code, 409)
        self.confirmed_count(1)
        self.assertEqual(self.stock("D007", "P001"), 16)

    def test_parallel_confirmations_leave_no_oversell(self):
        first = self.call("R003", "15:30")
        second = self.call("R002", "17:05")
        for call in (first, second):
            call.say("Please send 100 Parachute 500 ml")
            if not call.call["readback"]:
                call.say("No thanks")
            call.acknowledge()

        def submit(call):
            with self.app.test_client() as client:
                return client.post(call.path + "/turns", json={
                    "request_id": uuid4().hex, "version": call.call["version"], "text": "Yes",
                }).get_json()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(submit, (first, second)))
        self.assertEqual(sum(result["order"] is not None for result in results), 1)
        self.confirmed_count(1)
        self.assertEqual(self.stock("D001", "P001"), 34)
        loser = next(result for result in results if not result["order"])
        self.assertEqual(loser["lines"], [])
        self.assertIn("34", loser["transcript"][-1]["text"])

    def test_repeat_unanswered_call_is_bounded(self):
        info = {"contact_id": "TEST-0003", "mode": "text", "at": "2026-11-20T15:30"}
        for day in (20, 21):
            info["at"] = f"2026-11-{day}T15:30"
            ring = self.client.post("/api/calls", json=info)
            self.assertEqual(ring.status_code, 201)
            end = self.client.post("/api/calls/" + ring.get_json()["id"] + "/hang-up").get_json()
            self.assertEqual(end["outcome"], "no_answer")
            self.assertEqual(self.client.post("/api/calls", json=info).status_code, 409)
        info["at"] = "2026-11-22T15:30"
        self.assertEqual(self.client.post("/api/calls", json=info).get_json()["error"], "No-answer retry limit")
