"""Check the speech adapter contract without submitting calls to a third party."""

import base64
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from uuid import uuid4

import requests

from marico import create_app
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
