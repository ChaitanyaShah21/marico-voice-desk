"""Relay browser microphone frames to Saaras without giving the browser a key."""

import base64
import json
from threading import Lock
from math import isfinite
from time import monotonic

from flask import request
from flask_sock import Sock
from simple_websocket import ConnectionClosed
from websockets.exceptions import WebSocketException

from .service import Missing
from .speech import TRANSCRIPT_LIMIT


MAX_FRAME_BYTES = 6400  # 200 ms of 16 kHz, signed 16-bit mono PCM.
SESSION_SECONDS = 15 * 60
LIVE_STATUSES = {"ringing", "connected"}


def attach_live_speech(app, campaign):
    app.config["SOCK_SERVER_OPTIONS"] = {"max_message_size": MAX_FRAME_BYTES, "ping_interval": 25}
    socket_routes = Sock(app)
    microphone = Lock()

    @socket_routes.route("/api/calls/<call_id>/live-speech")
    def live_speech(browser, call_id):
        if request.headers.get("Origin") != request.host_url.rstrip("/"):
            browser.close(reason=1008, message="Use the local Voice Desk page.")
            return

        def send(event, **fields):
            browser.send(json.dumps({"event": event, **fields}, ensure_ascii=False))

        def active():
            call = campaign.get(call_id)
            return call["status"] in LIVE_STATUSES

        provider = campaign.voices.get("sarvam")
        try:
            call = campaign.get(call_id)
            if not provider or call["mode"] != "sarvam" or call["status"] not in LIVE_STATUSES:
                send("error", message="Place a Sarvam call before starting live speech.")
                return
            if not microphone.acquire(timeout=1.5):
                send("error", message="A live microphone is already connected. Close it before starting another.")
                return
            try:
                if not active():
                    send("error", message="This call has already ended.")
                    return
                with provider.realtime(call["store_name"]) as upstream:
                    relay(browser, upstream, send, active)
            finally:
                microphone.release()
        except ConnectionClosed:
            return
        except (Missing, WebSocketException, OSError, ValueError):
            if browser.connected:
                send("error", message="Sarvam live speech disconnected. Check the key or use Record one turn.")


def relay(browser, upstream, send, active):
    deadline = monotonic() + SESSION_SECONDS
    next_status_check = monotonic() + 1
    started = False
    while browser.connected:
        now = monotonic()
        if now >= deadline:
            send("error", message="Live speech reached its time limit. Start the microphone again.")
            return
        if now >= next_status_check:
            if not active():
                return
            next_status_check = now + 1

        chunk = browser.receive(timeout=0.015)
        if chunk is not None:
            if not started or not isinstance(chunk, bytes) or not 2 <= len(chunk) <= MAX_FRAME_BYTES or len(chunk) % 2:
                send("error", message="Unusable microphone audio. Restart live speech or record one turn.")
                return
            upstream.send(json.dumps({"event": "audio_input", "audio": base64.b64encode(chunk).decode("ascii")}))

        try:
            frame = json.loads(upstream.recv(timeout=0.015))
        except TimeoutError:
            continue
        if not isinstance(frame, dict):
            continue
        event = frame.get("event")
        if event == "session.begin":
            started = True
            send("ready")
        elif event in ("vad.speech_start", "vad.speech_end"):
            send(event)
        elif event in ("transcript.partial", "transcript.final"):
            text = frame.get("text")
            if isinstance(text, str) and 0 < len(text.strip()) <= TRANSCRIPT_LIMIT and any(c.isalnum() for c in text):
                fields = {"text": text.strip(), "language": frame.get("language")}
                end = frame.get("end_s")
                if event == "transcript.final" and type(end) in (int, float) and isfinite(end) and end >= 0:
                    fields["end_s"] = end
                send(event, **fields)
            elif event == "transcript.final":
                send("transcript.empty")
        elif event == "error":
            if frame.get("is_fatal", True):
                send("error", message="Sarvam live speech stopped. Check service access or record one turn.")
                return
            send("transcript.empty")
        elif event == "session.end":
            return
