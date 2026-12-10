"""Offline English, Hindi and Tamil voice through Whisper and Piper."""

from functools import cached_property, lru_cache
import io
from pathlib import Path
import threading
import wave

from .interpret import rule_turn
from .speech import ProviderError, TRANSCRIPT_LIMIT


VOICE_NAMES = {
    "en-IN": "en_US-lessac-medium",
    "hi-IN": "hi_IN-pratham-medium",
    "ta-IN": "ta_IN-google-medium",
}
TO_LOCALE = {"en": "en-IN", "hi": "hi-IN", "ta": "ta-IN"}
TO_LANGUAGE = {locale: code for code, locale in TO_LOCALE.items()}
PRONUNCIATION = {
    "hi-IN": {
        "Marico": "मैरिको", "Parachute Coconut Oil": "पैराशूट नारियल तेल",
        "Parachute": "पैराशूट", "Saffola Gold": "सफ़ोला गोल्ड",
        "Saffola Active": "सफ़ोला ऐक्टिव", "Saffola": "सफ़ोला",
        "Livon Serum": "लिवॉन सीरम", "Livon": "लिवॉन", "Set Wet": "सेट वेट",
        "Nihar": "निहार", "Friends Provisions": "फ्रेंड्स प्रोविज़न्स",
        "MRP": "एम आर पी",
    },
    "ta-IN": {
        "Marico": "மாரிகோ", "Parachute Coconut Oil": "பாராசூட் தேங்காய் எண்ணெய்",
        "Parachute": "பாராசூட்", "Saffola Gold": "சஃபோலா கோல்ட்", "Saffola": "சஃபோலா",
        "Livon Serum": "லிவான் சீரம்", "Livon": "லிவான்", "Set Wet": "செட் வெட்",
        "Nihar": "நிஹார்", "Mohammed Kirana Store": "முகமது கிரானா ஸ்டோர்",
        "MRP": "எம் ஆர் பி",
    },
}


class LocalVoice:
    mime_type = "audio/wav"

    def __init__(self, directory):
        self.root = Path(directory)
        self.asr_lock = threading.Lock()
        self.tts_lock = threading.Lock()
        self._require_files()
        try:
            from faster_whisper import WhisperModel
            import onnxruntime
            from piper_tts import PiperVoice
        except ImportError as exc:
            raise ValueError("Install the optional dependencies with requirements-local.txt.") from exc
        self.whisper_class = WhisperModel
        self.piper_class = PiperVoice
        onnxruntime.disable_telemetry_events()

    def _require_files(self):
        paths = [self.root / "whisper" / name for name in ("config.json", "model.bin", "tokenizer.json")]
        for voice in VOICE_NAMES.values():
            paths.extend(self.root / "voices" / f"{voice}{suffix}" for suffix in (".onnx", ".onnx.json"))
        missing = [path.name for path in paths if not path.is_file()]
        if missing:
            raise ValueError("Local voice models missing. Run scripts/download_voice_models.py first.")

    @cached_property
    def recognizer(self):
        return self.whisper_class(
            str(self.root / "whisper"), device="cpu", compute_type="int8", cpu_threads=4, local_files_only=True,
        )

    @lru_cache(maxsize=3)
    def voice(self, locale):
        model = self.root / "voices" / (VOICE_NAMES[locale] + ".onnx")
        return self.piper_class.load(model)

    @lru_cache(maxsize=48)
    def speak(self, text, locale):
        from piper_tts import SynthesisConfig

        for original, native in PRONUNCIATION.get(locale, {}).items():
            text = text.replace(original, native)
        buffer = io.BytesIO()
        try:
            with self.tts_lock, wave.open(buffer, "wb") as output:
                self.voice(locale).synthesize_wav(
                    text, output, syn_config=SynthesisConfig(sentence_silence=0.12),
                )
            return buffer.getvalue()
        except (RuntimeError, ValueError, OSError, KeyError, wave.Error) as exc:
            raise ProviderError("Local speech playback failed. Try Replay assistant.") from exc

    def transcribe(self, audio, mime, current_locale):
        waveform = decode_turn(audio)
        duration = len(waveform) / 16000
        if duration < 0.25 or abs(waveform).max(initial=0) < 0.012:
            return "", current_locale
        with self.asr_lock:
            preferred = TO_LANGUAGE.get(current_locale)
            language = preferred if duration < 1.65 else None
            options = dict(
                beam_size=3, condition_on_previous_text=False, temperature=0.0,
                vad_filter=False, no_speech_threshold=0.55, log_prob_threshold=-1.0,
            )
            try:
                segments, info = self.recognizer.transcribe(waveform, language=language, **options)
                segments = list(segments)
                if language is None and info.language not in TO_LOCALE and preferred:
                    segments, info = self.recognizer.transcribe(waveform, language=preferred, **options)
                    segments = list(segments)
            except (RuntimeError, ValueError, OSError) as exc:
                raise ProviderError("Local speech recognition failed. Try another clip.") from exc
        if any(segment.avg_logprob < -0.95 or segment.no_speech_prob > 0.62 for segment in segments):
            return "", current_locale
        transcript = " ".join(segment.text.strip() for segment in segments)
        if len(transcript) > TRANSCRIPT_LIMIT:
            raise ProviderError("That turn is too long. Please send one shorter request.")
        return transcript, TO_LOCALE.get(info.language, current_locale)

    @staticmethod
    def interpret(text, state, catalogue, speech_locale, last_prompt=""):
        return rule_turn(text, state, catalogue, speech_locale=speech_locale)


def decode_turn(audio):
    """Decode the first audio stream to mono 16 kHz with a decoded-length cap."""
    import av
    import numpy

    chunks = []
    sample_count = 0
    resampler = av.AudioResampler(format="s16", layout="mono", rate=16000)
    try:
        with av.open(io.BytesIO(audio), mode="r") as container:
            if not container.streams.audio:
                raise ValueError("No audio stream")
            for frame in container.decode(audio=0):
                for chunk in resampler.resample(frame):
                    sample_count += chunk.samples
                    if sample_count > 25 * 16000:
                        raise ProviderError("Please record one short turn under 25 seconds.")
                    chunks.append(chunk.to_ndarray().ravel())
            chunks.extend(chunk.to_ndarray().ravel() for chunk in resampler.resample(None))
    except (av.FFmpegError, RuntimeError, ValueError, OSError) as exc:
        raise ProviderError("Local speech input could not decode that audio. Try a new clip.") from exc
    if not chunks:
        return numpy.empty(0, dtype=numpy.float32)
    return numpy.concatenate(chunks).astype(numpy.float32) / 32768.0
