"""Check the speech adapter contract without submitting calls to a third party."""

import base64
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from collections import deque
from uuid import uuid4

import requests

from marico import create_app
from marico.interpret import rule_turn
from marico.realtime import relay
from marico.speech import Sarvam

from test_campaign import CallHarness


class FakeProviderHTTP:
    def __init__(self):
        self.calls = []
        self.transcript = "Please send 10 Parachute 500 ml"
        self.proposal = {"intent": "edit", "locale": "en-IN", "edits": [
            {"product": "Parachute 500 ml", "amount": "10", "operation": "set"},
        ]}
        self.failed = False

    def __call__(self, url, *, headers, timeout, **body):
        self.calls.append((url, headers, timeout, body))
        if self.failed:
            raise requests.Timeout("Injected network timeout")
        if url.endswith("/speech-to-text"):
            reply = {"transcript": self.transcript, "language_code": "en-IN"}
        elif url.endswith("/text-to-speech/stream"):
            response = requests.Response()
            response.status_code = 200
            response.headers["Content-Type"] = "audio/mpeg"
            response.raw = io.BytesIO(b"streamed audio fixture")
            return response
        elif url.endswith("/text-to-speech"):
            reply = {"audios": [base64.b64encode(b"test audio fixture").decode()]}
        else:
            reply = {"choices": [{"message": {"content": json.dumps(self.proposal)}}]}
        response = requests.Response()
        response.status_code = 200
        response._content = json.dumps(reply).encode()
        return response


class VoiceContractTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.provider = FakeProviderHTTP()
        self.app = create_app(
            database=Path(directory.name) / "contract.sqlite3",
            provider=Sarvam("test-only-credential", post=self.provider),
        )
        self.client = self.app.test_client()

    def call(self):
        return CallHarness(self.client, "R064", "10:30", mode="sarvam", locale="en-IN")

    def audio_turn(self, call, turn_id=None):
        return self.client.post(call.path + "/turns", data={
            "audio": (io.BytesIO(b"test microphone fixture"), "turn.webm"),
            "version": str(call.call["version"]), "request_id": turn_id or uuid4().hex,
        }, content_type="multipart/form-data")

    def live_turn(self, call, text, heard=False, locale="hi-IN"):
        latest = call.call["transcript"][-1]["message_id"]
        result = self.client.post(call.path + "/turns", json={
            "text": text, "source": "sarvam_audio", "speech_locale": locale,
            "request_id": uuid4().hex, "version": call.call["version"],
            "heard_message_id": latest if heard else None,
        })
        self.assertEqual(result.status_code, 200, result.get_json())
        call.call = result.get_json()
        return call.call["transcript"][-1]["text"]

    def test_audio_transport_schema_and_playback_gate(self):
        call = self.call()
        result = self.audio_turn(call)
        self.assertEqual(result.status_code, 200, result.get_json())
        call.call = result.get_json()
        stt = self.provider.calls[-1]
        self.assertTrue(stt[0].endswith("/speech-to-text"))
        self.assertEqual(stt[3]["data"]["language_code"], "unknown")
        self.assertFalse(any(endpoint.endswith("/chat/completions") for endpoint, *_ in self.provider.calls))
        self.assertEqual(call.basket, {"P001": 10})
        call.say("No thanks")
        msg = call.call["transcript"][-1]
        returned = self.client.get(call.path + "/audio/" + msg["message_id"])
        self.assertEqual(returned.mimetype, "audio/mpeg")
        self.assertEqual(returned.data, b"test audio fixture")
        self.assertEqual(self.provider.calls[-1][3]["json"]["language_code"], "en-IN")
        self.assertEqual(call.acknowledge("read").status_code, 409)
        self.assertEqual(call.acknowledge("played").status_code, 200)
        call.say("Yes, place the order")
        self.assertEqual(call.call["order"]["order_value_inr"], 1760)

    def test_provider_timeout_allows_safe_retry(self):
        call = self.call()
        before = call.call
        self.provider.failed = True
        retry_id = uuid4().hex
        error = self.audio_turn(call, retry_id)
        self.assertEqual(error.status_code, 503)
        self.assertEqual(self.client.get(call.path).get_json(), before)
        self.provider.failed = False
        result = self.audio_turn(call, retry_id)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.get_json()["lines"][0]["quantity"], 10)

    def test_streams_greeting_but_buffers_confirmation_readback(self):
        call = self.call()
        greeting = call.call["transcript"][0]["message_id"]
        response = self.client.get(call.path + "/audio/" + greeting + "?stream=1")
        self.assertEqual(response.data, b"streamed audio fixture")
        self.assertTrue(self.provider.calls[-1][0].endswith("/text-to-speech/stream"))
        self.assertTrue(self.provider.calls[-1][3]["stream"])
        response.close()

        call.say("I’ll take five Parachute 500 ml bottles")
        if call.call["readback"] is None:
            call.say("No thanks")
        self.assertEqual(call.basket, {"P001": 5})
        summary_id = call.call["transcript"][-1]["message_id"]
        summary = self.client.get(call.path + "/audio/" + summary_id + "?stream=1")
        self.assertEqual(summary.data, b"test audio fixture")
        self.assertTrue(self.provider.calls[-1][0].endswith("/text-to-speech"))
        self.assertIsNone(call.call["order"])

    def test_haji_is_only_a_contextual_acknowledgement(self):
        call = CallHarness(self.client, "R003", "15:30", mode="sarvam", shop=False)
        call.say("Haji.")
        self.assertEqual(call.call["phase"], "permission")
        call.say("હાજી.")
        self.assertEqual(call.call["phase"], "shop")
        call.say("I’ll take five Parachute 500 ml bottles")
        call.say("No thanks")
        call.acknowledge("played")
        call.say("Haji.")
        self.assertIsNone(call.call["order"])

    def test_sarvam_source_is_constrained_to_its_call_mode(self):
        call = CallHarness(self.client, "R003", "15:30")
        result = self.client.post(call.path + "/turns", json={
            "text": "send ten Parachute 500 ml", "source": "sarvam_audio",
            "request_id": uuid4().hex, "version": call.call["version"],
        })
        self.assertEqual(result.status_code, 409)

    def test_live_continuation_does_not_answer_an_unheard_question(self):
        call = CallHarness(self.client, "R003", "15:30", mode="sarvam", shop=False)
        self.live_turn(call, "जी हां।")
        self.assertEqual(call.call["phase"], "verify")
        self.live_turn(call, "जी हां।", heard=True)
        self.assertEqual(call.call["phase"], "permission")
        self.live_turn(call, "जी हां।")
        self.assertEqual(call.call["phase"], "permission")
        self.live_turn(call, "जी हां।", heard=True)
        self.assertEqual(call.call["phase"], "shop")
        self.assertIn("किस सामान का स्टॉक कम", self.live_turn(call, "मैं Marico Set Wet का order संभालता हूँ।"))
        self.assertEqual(call.basket, {})
        self.assertEqual(call.call["tasks"], [])

    def test_live_short_answer_cannot_accept_unheard_offer(self):
        call = CallHarness(self.client, "R003", "15:30", mode="sarvam")
        call.say("Please send 10 Parachute 500 ml")
        self.assertIn("Livon", self.live_turn(call, "हाँ।"))
        self.assertEqual(call.basket, {"P001": 10})
        self.live_turn(call, "Actually, make the Parachute 500 ml 15 pieces")
        self.assertEqual(call.basket, {"P001": 15})
        self.live_turn(call, "Yes, place the order")
        self.assertIsNone(call.call["order"])

    def test_live_mixed_language_identity_and_go_ahead(self):
        call = CallHarness(self.client, "R003", "15:30", mode="sarvam", shop=False)
        campaign = self.app.extensions["campaign"]
        state = {"phase": "verify", "locale": "hi-IN", "basket": {}, "summary": None, "focus": None, "pending": None}
        turn = rule_turn("ji haan mai fridns provision ke order dekhta hu", state, campaign.catalogue)
        self.assertEqual(turn.intent, "identity")
        self.live_turn(call, "Friends Provisions के order देखता हूं।")
        self.assertEqual(call.call["phase"], "permission")
        state["phase"] = "permission"
        for reply in ("बोलिए।", "हां हां बोलिए।", "हाँ, बोलिए।", "जी बताइए", "haan ji boliye"):
            with self.subTest(reply=reply):
                self.assertEqual(rule_turn(reply, state, campaign.catalogue).intent, "permission_granted")
        self.assertIn("किस सामान का स्टॉक कम", self.live_turn(call, "हां हां बोलिए।"))
        self.assertEqual(call.call["phase"], "shop")
        self.assertEqual(call.basket, {})
        self.assertEqual(call.call["tasks"], [])
        self.assertEqual(self.provider.calls, [])

    def test_live_opening_rephrases_and_stops_after_heard_misses(self):
        call = CallHarness(self.client, "R003", "15:30", mode="sarvam", shop=False)
        self.live_turn(call, "जी हाँ।", heard=True)
        first = self.live_turn(call, "हाँ।")
        second = self.live_turn(call, "हाँ।")
        self.assertNotEqual(first, second)
        # Two rephrasings and one plain yes/no prompt come before the call ends.
        prompts = [self.live_turn(call, "आवाज़ आ रही है।", heard=True) for _ in range(4)]
        self.assertEqual(len(set(prompts)), 4)
        self.assertIn("हाँ", prompts[2])
        self.assertEqual(call.call["outcome"], "hangup")
        self.assertEqual(call.call["tasks"], [])

    def test_opening_model_labels_require_phase_and_evidence(self):
        call = CallHarness(self.client, "R003", "15:30", mode="sarvam", shop=False)
        self.provider.proposal = {"intent": "accept", "evidence": "Friends Provisions"}
        self.live_turn(call, "जी, खरीदारी मेरे जिम्मे है।", heard=True)
        self.assertEqual(call.call["phase"], "verify")
        self.provider.proposal = {"intent": "accept", "evidence": "खरीदारी मेरे जिम्मे है"}
        self.live_turn(call, "जी, खरीदारी मेरे जिम्मे है।", heard=True)
        self.assertEqual(call.call["phase"], "permission")
        self.provider.proposal = {"intent": "accept", "evidence": "आप अपनी बात रख सकते हैं"}
        self.live_turn(call, "आप अपनी बात रख सकते हैं।")
        self.assertEqual(call.call["phase"], "permission")
        self.live_turn(call, "आप अपनी बात रख सकते हैं।", heard=True)
        self.assertEqual(call.call["phase"], "shop")
        self.assertEqual(call.basket, {})

    def test_invitation_never_accepts_an_add_on_or_readback(self):
        call = CallHarness(self.client, "R003", "15:30", mode="sarvam")
        call.say("Please send 10 Parachute 500 ml")
        self.live_turn(call, "हाँ, बोलिए।", heard=True)
        self.assertEqual(call.basket, {"P001": 10})
        call.say("Read it back")
        self.assertEqual(call.acknowledge("played").status_code, 200)
        self.live_turn(call, "हां हां बोलिए।", heard=True)
        self.assertIsNone(call.call["order"])

    def test_named_quantity_uses_the_selected_jasmine_pack(self):
        call = CallHarness(self.client, "R087", mode="sarvam")
        self.assertIn("Jasmine", self.live_turn(call, "200 ml Advance Jasmine चाहिए।", heard=True))
        prompt = self.live_turn(call, "I want 50 pieces, 15 pieces, 15, 15 pieces.", heard=True, locale="en-IN")
        self.assertIn("50, 15", prompt)
        self.assertIn("Jasmine 200 ml", prompt)
        self.assertEqual(call.basket, {})
        self.live_turn(call, "As I said, 15.", locale="en-IN")
        self.assertEqual(call.basket, {"P004": 15})
        self.assertIsNone(call.call["order"])

    def test_paired_parachute_order_retains_both_variants_across_followups(self):
        call = CallHarness(self.client, "R087", mode="sarvam", shop=False)
        self.live_turn(call, "Ji haan.", heard=True)
        first = self.live_turn(call, "Go on.")
        self.assertEqual(call.call["phase"], "shop")
        self.assertNotEqual(first, self.live_turn(call, "Go on."))
        prompt = self.live_turn(call, (
            "Parachute का oil चाहिए मेरे को, normal वाला भी और advance जो दूसरा वाला version आता है वो भी, "
            "दोनों मेरे को 1-1 box चाहिए।"
        ))
        self.assertIn("Advansed", prompt)
        self.assertIn("30", self.live_turn(call, "30 piece का एक box I guess. 30-30 piece देखो दोनों ही चाहिए।"))
        # One product family at a time keeps the spoken choice short.
        self.assertIn("Coconut Oil 500", self.live_turn(call, "हाँ तो मेरे को 15 piece चाहिए।", heard=True))
        self.assertIn("सिर्फ़ पैक", self.live_turn(call, "अभी तो बताया मैंने पीछे, भूल गया इतनी जल्दी।", heard=True))
        self.assertEqual(call.basket, {})
        self.live_turn(call, "Parachute oil, 15 packet, 15 bottle mining.", heard=True)
        self.assertIn("Coconut Oil", self.live_turn(call, "200 ml Advance Jasmine.", heard=True))
        self.assertEqual(call.basket, {"P004": 15})
        self.assertIsNone(call.call["readback"])
        self.assertIn("8", self.live_turn(call, "Parachute Coconut Oil 200 ml.", heard=True))
        self.live_turn(call, "ठीक है, 5 pieces।", heard=True)
        self.assertEqual(call.basket, {"P004": 15, "P002": 5})
        self.assertIsNone(call.call["order"])
        summary = self.live_turn(call, "Read it back.", heard=True, locale="en-IN")
        self.assertIn("Jasmine", summary)
        self.assertIn("Coconut Oil", summary)
        self.assertEqual(call.acknowledge("played").status_code, 200)
        self.live_turn(call, "Yes, place the order.", heard=True, locale="en-IN")
        self.assertEqual(len(call.call["order"]["lines"]), 2)

    def test_sarvam_clarifies_once_before_offering_a_human(self):
        call = self.call()
        self.assertIn("say that again", self.live_turn(call, "Could you sort something out?", heard=True, locale="en-IN"))
        self.assertIn("representative", self.live_turn(call, "Could you sort something out?", heard=True, locale="en-IN"))
        self.live_turn(call, "Yes")
        self.assertEqual(call.call["tasks"], [])
        self.live_turn(call, "Yes", heard=True)
        self.assertEqual(call.call["tasks"][0]["kind"], "human")


    def test_model_cannot_turn_ambiguous_utterance_into_confirmation(self):
        call = self.call()
        call.say("Please send 10 Parachute 500 ml")
        call.say("No thanks")
        call.acknowledge("played")
        self.provider.proposal = {"intent": "affirm", "locale": "en-IN", "edits": []}
        call.say("Maybe we will see")
        self.assertIsNone(call.call["order"])
        self.assertIsNone(call.call["readback"])

    def test_model_copied_spans_cannot_invent_a_product_or_quantity(self):
        call = self.call()
        self.provider.proposal = {"intent": "edit", "locale": "en-IN", "edits": [
            {"product": "Parachute 500 ml", "amount": "15", "operation": "set"},
        ]}
        call.say("Could you sort something out?")
        self.assertEqual(call.basket, {})
        self.assertIsNone(call.call["order"])

    def test_model_only_resolves_catalogue_questions(self):
        call = self.call()
        call.say("What is the price of Parachute 500 ml?")
        self.provider.proposal = {"intent": "quote", "product": ""}
        self.assertIn("176", call.say("What's the damage on that one?"))
        endpoint, _, _, body = self.provider.calls[-1]
        self.assertTrue(endpoint.endswith("/chat/completions"))
        self.assertEqual(body["json"]["response_format"]["type"], "json_schema")
        self.provider.proposal = {"intent": "complaint", "product": ""}
        call.say("Could you sort something out?")
        self.assertEqual(call.call["tasks"], [])
        self.assertEqual(call.basket, {})

    def test_model_answers_unfamiliar_questions_without_touching_the_order(self):
        call = self.call()
        info = call.say("Livon ke baare mein thoda samjhao na")
        self.assertIn("Livon Serum", info)
        self.assertIn("84", info)
        self.provider.proposal = {"intent": "browse", "product": ""}
        self.assertIn("Saffola Gold", call.say("Aur kya kya rakhte ho aap log"))
        self.assertEqual(self.provider.calls[-1][0].rsplit("/", 1)[-1], "completions")
        self.provider.proposal = {"intent": "identity_question", "product": ""}
        self.assertIn("Marico", call.say("Achha, aapka naam kya hai waise"))
        self.provider.proposal = {"intent": "total_question", "product": ""}
        call.say("Kitne ka maal banta hai sab milake")
        self.assertEqual(call.basket, {})
        self.assertIsNone(call.call["order"])


    def test_short_hindi_answers_in_the_opening(self):
        call = CallHarness(self.client, "R003", "15:30", mode="sarvam", shop=False)
        call.say("Ji.")
        self.assertEqual(call.call["phase"], "permission")
        call.say("Ji.")
        self.assertEqual(call.call["phase"], "shop")
        other = CallHarness(self.client, "R087", "15:30", mode="sarvam", shop=False)
        other.say("Hello?")
        self.assertEqual(other.call["phase"], "verify")
        other.say("Muche.")
        self.assertEqual(other.call["phase"], "permission")

    def test_model_sees_the_question_and_can_only_cite_a_spoken_count(self):
        call = self.call()
        call.say("Set Wet deodorant kitna available hai?")
        self.provider.proposal = {"intent": "quantity", "count": "40"}
        call.say("uske 25 rakh lena bhaiya jaldi")
        self.assertEqual(call.basket, {})
        body = self.provider.calls[-1][3]["json"]
        self.assertIn("assistant_last_said", body["messages"][1]["content"])
        self.assertIn("Set Wet Deodorant", json.loads(body["messages"][1]["content"])["assistant_last_said"])
        self.provider.proposal = {"intent": "quantity", "count": "25"}
        call.say("uske 25 rakh lena bhaiya jaldi")
        self.assertEqual(call.basket, {"P015": 25})
        self.assertIsNone(call.call["order"])


class LiveRelayTests(unittest.TestCase):
    def test_partial_and_final_events_remain_distinct(self):
        class Browser:
            connected = True
            frames = deque((None, bytes(3200), None, None, None, None))

            def receive(self, *, timeout):
                return self.frames.popleft()

        class Provider:
            frames = deque((
                {"event": "session.begin"}, {"event": "vad.speech_start"},
                {"event": "transcript.partial", "text": "Haan"}, {"event": "vad.speech_end"},
                {"event": "transcript.final", "text": "Haji.", "language": "en-IN", "end_s": 1.2}, {"event": "session.end"},
            ))
            sent = []

            def recv(self, *, timeout):
                return json.dumps(self.frames.popleft())

            def send(self, frame):
                self.sent.append(json.loads(frame))

        upstream = Provider()
        events = []
        relay(Browser(), upstream, lambda event, **fields: events.append((event, fields)), lambda: True)
        self.assertEqual([event for event, _ in events], ["ready", "vad.speech_start", "transcript.partial",
                                                        "vad.speech_end", "transcript.final"])
        self.assertEqual(events[-1][1], {"text": "Haji.", "language": "en-IN", "end_s": 1.2})
        self.assertEqual(base64.b64decode(upstream.sent[0]["audio"]), bytes(3200))
