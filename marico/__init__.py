"""Local Marico General Trade call simulator."""

import os
from pathlib import Path
import re

from flask import Flask, Response, jsonify, render_template, request
from werkzeug.exceptions import BadRequest, Forbidden, RequestEntityTooLarge

from .catalogue import Catalogue
from .realtime import attach_live_speech
from .service import Campaign, Missing
from .speech import ProviderError, Sarvam, TRANSCRIPT_LIMIT
from .store import Conflict, Store


ROOT = Path(__file__).resolve().parent.parent
DEFAULT_BOOK = ROOT / "Marico_Synthetic_Data.xlsx"
AUDIO_LIMIT = 1_600_000
REQUEST_ID = re.compile(r"^[A-Za-z0-9_-]{8,80}$")


def create_app(workbook=DEFAULT_BOOK, database=None, provider=None, local_models=None):
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = AUDIO_LIMIT + 100_000
    app.config["TRUSTED_HOSTS"] = ["localhost", "127.0.0.1", "[::1]"]
    book = Catalogue(workbook)
    database = database or os.environ.get("MARICO_DB_PATH") or ROOT / "instance" / "simulator.sqlite3"
    key = os.environ.get("SARVAM_API_KEY")
    provider = provider or (Sarvam(key) if key else None)
    voices = {"sarvam": provider} if provider else {}
    local_models = local_models or os.environ.get("MARICO_LOCAL_MODELS")
    if local_models:
        from .local_voice import LocalVoice
        voices["local"] = LocalVoice(local_models)
    campaign = Campaign(book, Store(database, book), voices)
    app.extensions["campaign"] = campaign
    attach_live_speech(app, campaign)

    def json_body():
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            raise BadRequest("Supply a JSON object.")
        return body

    def string(body, field, *, limit=160, allow_empty=False):
        value = body.get(field)
        if not isinstance(value, str) or len(value) > limit or (not value.strip() and not allow_empty):
            raise BadRequest(f"Invalid {field}.")
        return value.strip()

    def turn_fields(body):
        request_id = string(body, "request_id", limit=80)
        if not REQUEST_ID.fullmatch(request_id):
            raise BadRequest("Invalid turn ID.")
        version = body.get("version")
        if isinstance(version, str) and version.isascii() and version.isdecimal() and len(version) <= 9:
            version = int(version)
        if type(version) is not int or version < 0:
            raise BadRequest("Invalid call version.")
        return request_id, version

    @app.before_request
    def same_origin_api():
        if not request.path.startswith("/api/"):
            return
        origin = request.headers.get("Origin")
        fetch_site = request.headers.get("Sec-Fetch-Site")
        if (origin is not None and origin != request.host_url.rstrip("/")) or fetch_site in {"cross-site", "same-site"}:
            raise Forbidden("Use the simulator from its own localhost page.")

    @app.after_request
    def response_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; connect-src 'self' ws://localhost:* ws://127.0.0.1:*; "
            "media-src 'self' blob:; frame-ancestors 'none'; "
            "object-src 'none'; base-uri 'none'; form-action 'self'"
        )
        if request.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.errorhandler(BadRequest)
    def bad_request(error):
        return jsonify(error=error.description), 400

    @app.errorhandler(Forbidden)
    def forbidden(error):
        return jsonify(error=error.description), 403

    @app.errorhandler(ValueError)
    def invalid_value(error):
        return jsonify(error=str(error)), 400

    @app.errorhandler(RequestEntityTooLarge)
    def too_large(_):
        return jsonify(error="The audio clip is too large. Record a shorter turn."), 413

    @app.errorhandler(Missing)
    def missing(error):
        return jsonify(error=str(error)), 404

    @app.errorhandler(Conflict)
    def state_conflict(error):
        return jsonify(error=str(error)), 409

    @app.errorhandler(ProviderError)
    def unavailable(error):
        return jsonify(error=str(error)), 503

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.get("/api/config")
    def config():
        return jsonify(
            sarvam_configured="sarvam" in voices, local_configured="local" in voices,
            clock=campaign.default_time.isoformat(timespec="minutes")[:16],
            snapshot=book.snapshot.isoformat(),
            retailer_count=len(book.retailers),
            sku_count=len(book.products),
            scenario_count=len(book.scenarios),
        )

    @app.get("/api/retailers")
    def retailers():
        return jsonify(campaign.retailers(campaign.clock(request.args.get("at"))))

    @app.get("/api/scenarios")
    def scenarios():
        return jsonify(book.scenarios)

    @app.get("/api/calls")
    def recent_calls():
        return jsonify(campaign.recent())

    @app.post("/api/calls")
    def start_call():
        body = json_body()
        return jsonify(campaign.start(
            string(body, "contact_id"), campaign.clock(body.get("at")), string(body, "mode"),
            retry_of=string(body, "retry_of") if "retry_of" in body else None,
        )), 201

    @app.get("/api/calls/<call_id>")
    def get_call(call_id):
        return jsonify(campaign.get(call_id))

    @app.post("/api/calls/<call_id>/answer")
    def answer_call(call_id):
        return jsonify(campaign.answer(call_id))

    @app.post("/api/calls/<call_id>/hang-up")
    def end_call(call_id):
        return jsonify(campaign.hang_up(call_id))

    @app.post("/api/calls/<call_id>/readback")
    def acknowledge_readback(call_id):
        body = json_body()
        return jsonify(campaign.acknowledge(call_id, string(body, "token"), string(body, "channel")))

    @app.post("/api/calls/<call_id>/turns")
    def input_turn(call_id):
        if request.mimetype == "multipart/form-data":
            request_id, version = turn_fields(request.form)
            clip = request.files.get("audio")
            if clip is None:
                raise BadRequest("Attach the recorded microphone audio.")
            audio = clip.read(AUDIO_LIMIT + 1)
            if not audio or len(audio) > AUDIO_LIMIT:
                raise BadRequest("Use a non-empty microphone clip below 1.6 MB.")
            return jsonify(campaign.turn(call_id, request_id, version, audio=audio, mime=clip.mimetype))
        body = json_body()
        request_id, version = turn_fields(body)
        source = body.get("source", "text")
        if not isinstance(source, str) or source not in {"text", "browser_audio", "sarvam_audio"}:
            raise BadRequest("Unknown transcript source.")
        locale = body.get("speech_locale")
        if locale is not None and not isinstance(locale, str):
            raise BadRequest("Invalid microphone language.")
        low_confidence = body.get("low_confidence", False)
        if type(low_confidence) is not bool:
            raise BadRequest("Invalid recognition confidence.")
        heard_message = body.get("heard_message_id")
        if heard_message is not None and (source != "sarvam_audio" or not isinstance(heard_message, str)
                                          or re.fullmatch(r"[a-f0-9]{32}", heard_message) is None):
            raise BadRequest("Invalid playback context.")
        text = string(body, "text", limit=TRANSCRIPT_LIMIT, allow_empty=low_confidence)
        return jsonify(campaign.turn(
            call_id, request_id, version, text=text, source=source, speech_locale=locale,
            low_confidence=low_confidence, heard_message_id=heard_message,
        ))

    @app.get("/api/calls/<call_id>/audio/<message_id>")
    def voice_reply(call_id, message_id):
        voice, message = campaign.audio_message(call_id, message_id)
        text, locale = message["text"], message["locale"]
        if request.args.get("stream") == "1" and isinstance(voice, Sarvam) and not message.get("readback_token"):
            upstream = voice.stream_speech(text, locale)
            reply = Response(upstream.iter_content(chunk_size=1024), mimetype=voice.mime_type)
            reply.call_on_close(upstream.close)
            return reply
        if isinstance(voice, Sarvam):
            audio = voice.speak(text, locale, readback=bool(message.get("readback_token")))
        else:
            audio = voice.speak(text, locale)
        return Response(audio, mimetype=voice.mime_type)

    @app.get("/api/calls/<call_id>/order")
    def order_receipt(call_id):
        order = campaign.order(call_id)
        response = jsonify(order)
        if request.args.get("download") == "1":
            response.headers.set("Content-Disposition", "attachment", filename=order["order_id"] + ".json")
        return response

    return app
