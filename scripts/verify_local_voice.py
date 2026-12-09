"""Replay synthesized retailer speech through the actual local voice stack."""

import argparse
import io
import json
import math
import os
from pathlib import Path
import platform
import statistics
import sys
from tempfile import TemporaryDirectory
from time import perf_counter
from uuid import uuid4
import wave

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from marico import create_app


class AudioRehearsal:
    def __init__(self, app, report):
        self.client = app.test_client()
        self.voice = app.extensions["campaign"].voices["local"]
        self.report = report

    def start(self, retailer, clock):
        response = self.client.post("/api/calls", json={
            "contact_id": f"TEST-{retailer[1:].zfill(4)}", "mode": "local",
            "at": f"2026-11-20T{clock}",
        })
        assert response.status_code == 201, response.get_json()
        self.path = "/api/calls/" + response.get_json()["id"]
        self.call = self.client.post(self.path + "/answer").get_json()
        self.play_reply()

    def play_reply(self):
        last = self.call["transcript"][-1]
        response = self.client.get(self.path + "/audio/" + last["message_id"])
        assert response.status_code == 200, response.get_json()
        with wave.open(io.BytesIO(response.data), "rb") as clip:
            assert clip.getnframes() > 1000
        if self.call["readback"] and not self.call["readback"]["acknowledged"]:
            acknowledged = self.client.post(self.path + "/readback", json={
                "token": self.call["readback"]["token"], "channel": "played",
            })
            assert acknowledged.status_code == 200, acknowledged.get_json()
            self.call = acknowledged.get_json()

    def say(self, text, locale, *, play=True):
        from piper_tts import SynthesisConfig

        fixture = io.BytesIO()
        with wave.open(fixture, "wb") as clip:
            self.voice.voice(locale).synthesize_wav(
                text, clip, syn_config=SynthesisConfig(noise_scale=0.0, noise_w_scale=0.0),
            )
        started = perf_counter()
        response = self.client.post(self.path + "/turns", data={
            "request_id": uuid4().hex, "version": str(self.call["version"]),
            "audio": (io.BytesIO(fixture.getvalue()), "retailer.wav", "audio/wav"),
        }, content_type="multipart/form-data")
        assert response.status_code == 200, response.get_json()
        self.call = response.get_json()
        inference_elapsed = 1000 * (perf_counter() - started)
        if play:
            self.play_reply()
        record = {
            "retailer": self.call["retailer_id"], "input": text, "audio_language": locale,
            "recognized": self.call["transcript"][-2]["text"],
            "interpreter": self.call["transcript"][-2]["interpreter"],
            "detected_intent": self.call["transcript"][-2]["intent"],
            "reply": self.call["transcript"][-1]["text"], "reply_language": self.call["locale"],
            "phase": self.call["phase"], "basket": self.basket(),
            "write_inference_ms": round(inference_elapsed, 1),
            "inference_and_synthesis_ms": round(1000 * (perf_counter() - started), 1),
        }
        self.report["turns"].append(record)
        print(json.dumps(record, ensure_ascii=False), flush=True)
        return self.call["transcript"][-1]["text"]

    def basket(self):
        return {line["sku"]: line["quantity"] for line in self.call["lines"]}

    def greet(self, locale):
        response = {"hi-IN": "हाँ जी।", "en-IN": "Yes, I do.", "ta-IN": "ஆமாம், ஆர்டர் செய்வது நான்தான்."}[locale]
        self.say(response, locale)
        if self.call["phase"] == "verify":
            self.say(response, locale)
        assert self.call["phase"] == "permission", self.call["transcript"][-2:]
        consent = {"hi-IN": "हाँ, अभी बात कर सकते हैं।", "en-IN": "Yes, please.", "ta-IN": "ஆமாம், இப்போது பேசலாம்."}[locale]
        self.say(consent, locale)
        assert self.call["phase"] == "shop", self.call["transcript"][-2:]


def main_order(demo):
    demo.start("R003", "15:30")
    demo.greet("hi-IN")
    demo.say("पैराशूट, पाँच सौ एम एल का स्टॉक कम है।", "hi-IN")
    if "6" not in demo.call["transcript"][-1]["text"]:
        demo.say("I am running low on Parachute Coconut Oil five hundred milliliters.", "en-IN")
    assert "6" in demo.call["transcript"][-1]["text"], "Expected purchase-history cue"
    demo.say("पैराशूट पाँच सौ एम एल के एक दर्जन बोतल दे दीजिए।", "hi-IN")
    if not demo.basket():
        demo.say("Please send a dozen Parachute five hundred milliliter bottles.", "en-IN")
    assert demo.basket() == {"P001": 12}, demo.basket()
    locale = demo.call["locale"]
    demo.say("हाँ जी।" if locale == "hi-IN" else "Yes, please.", locale)
    assert demo.basket() == {"P001": 12, "P013": 2}, demo.basket()
    demo.say("Actually, please make the Parachute five hundred milliliter fifteen pieces.", "en-IN")
    assert demo.basket() == {"P001": 15, "P013": 2}, demo.basket()
    assert demo.call["locale"] == "en-IN"
    demo.say("Yes, place the order.", "en-IN")
    order = demo.call["order"]
    assert order and order["order_value_inr"] == 2808, order
    return order


def tamil_order(demo):
    demo.start("R031", "12:30")
    demo.greet("ta-IN")
    demo.say("பாராசூட் ஐநூறு மில்லி லிட்டர் ஐந்து பேக் கொடுங்கள்.", "ta-IN")
    assert demo.basket() == {"P001": 5}, demo.basket()
    demo.say("ஆம் உறுதி செய்யுங்கள்.", "ta-IN")
    assert demo.call["order"] and demo.call["order"]["order_value_inr"] == 880
    return demo.call["order"]


def stock_case(demo):
    demo.start("R064", "10:30")
    demo.greet("hi-IN")
    demo.say("Please send ten Parachute Coconut Oil two hundred milliliter bottles.", "en-IN")
    assert "out of stock" in demo.call["transcript"][-1]["text"], demo.call["transcript"][-2:]
    assert demo.basket() == {} and demo.call["order"] is None
    demo.client.post(demo.path + "/hang-up")


def boxes_case(demo):
    demo.start("R067", "15:30")
    demo.greet("hi-IN")
    demo.say("Please send two boxes of Parachute five hundred milliliter.", "en-IN")
    assert "box size" in demo.call["transcript"][-1]["text"], demo.call["transcript"][-2:]
    assert demo.basket() == {}
    demo.say("Ten pieces.", "en-IN")
    assert demo.basket() == {"P001": 10}, demo.basket()
    demo.client.post(demo.path + "/hang-up")


def complaint_case(demo):
    demo.start("R039", "12:30")
    demo.greet("hi-IN")
    demo.say("Please note my previous order arrived with the wrong quantity.", "en-IN")
    assert demo.call["outcome"] == "escalated"
    assert demo.call["tasks"][0]["kind"] == "human" and demo.call["order"] is None


def callback_case(demo):
    demo.start("R002", "17:05")
    demo.greet("hi-IN")
    demo.say("No order today. Can you call back after six p.m.?", "en-IN")
    assert demo.call["outcome"] == "callback_queued"
    assert "18:15" in demo.call["tasks"][0]["due_at"] and demo.call["order"] is None


def commercial_constraints(demo):
    demo.start("R004", "15:30")
    demo.greet("hi-IN")
    demo.say("I still have fifteen Parachute five hundred milliliter bottles.", "en-IN")
    assert demo.call["transcript"][-2]["intent"] == "shelf_stock", demo.call["transcript"][-2:]
    assert demo.basket() == {}
    demo.say("My maximum budget is seven hundred rupees.", "en-IN")
    assert demo.call["budget_inr"] == 700, demo.call["transcript"][-2:]
    demo.say("Please send five Parachute five hundred milliliter bottles.", "en-IN")
    assert demo.basket() == {} and demo.call["readback"] is None
    demo.say("Send three Parachute five hundred milliliter bottles if you can deliver tomorrow.", "en-IN")
    assert demo.call["commercial_hold"] and demo.basket() == {}
    demo.say("Yes, please.", "en-IN")
    assert demo.call["outcome"] == "escalated" and demo.call["order"] is None
    assert "tomorrow" in demo.call["tasks"][0]["detail"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models", default="instance/models")
    parser.add_argument("--report", default="instance/evidence/local-voice.json")
    cases = {
        "order": main_order, "tamil": tamil_order, "stock": stock_case,
        "boxes": boxes_case, "complaint": complaint_case, "callback": callback_case,
        "constraints": commercial_constraints,
    }
    parser.add_argument("--case", choices=["all", *cases], default="all")
    args = parser.parse_args()
    os.environ.pop("SARVAM_API_KEY", None)
    report = {
        "method": "Piper-generated scripted retailer WAV input through real Faster Whisper, Flask, SQLite and Piper output. "
                  "Read-back acknowledged after WAV verification. No physical microphone or PSTN.",
        "host": {"platform": platform.machine(), "cpu_count": os.cpu_count(), "python": platform.python_version()},
        "turns": [], "cases": {},
    }
    with TemporaryDirectory(prefix="marico-voice-") as directory:
        app = create_app(database=Path(directory) / "check.sqlite3", local_models=args.models)
        demo = AudioRehearsal(app, report)
        for name, run in cases.items():
            if args.case != "all" and args.case != name:
                continue
            try:
                result = run(demo)
                report["cases"][name] = {"result": "pass"}
                if result:
                    report["cases"][name]["order"] = result
            except (AssertionError, KeyError) as exc:
                report["cases"][name] = {"result": "fail", "detail": str(exc)}
                print(f"{name} failed: {exc}", file=sys.stderr)
    if report["turns"]:
        timings = [item["inference_and_synthesis_ms"] for item in report["turns"]]
        report["timings"] = {
            "samples": len(timings), "median_ms": round(statistics.median(timings), 1),
            "p95_ms": sorted(timings)[math.ceil(.95 * len(timings)) - 1],
            "max_ms": max(timings), "first_ms": timings[0],
        }
    path = Path(args.report)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(f"Wrote {path}")
    return any(case["result"] == "fail" for case in report["cases"].values())


if __name__ == "__main__":
    raise SystemExit(main())
