"use strict";

async function openLiveMicrophone(path, onEvent, muteCapture) {
  let stream;
  let ctx;
  let websocket;
  let closed = false;
  let audioClockStart;
  let audioMilliseconds = 0;
  const stop = () => {
    if (closed) return;
    closed = true;
    stream?.getTracks().forEach((track) => track.stop());
    if (ctx) void ctx.close().catch(() => {});
    if (websocket && websocket.readyState < WebSocket.CLOSING) websocket.close();
  };

  try {
    ctx = new AudioContext();
    if (ctx.sampleRate < 16000) throw new Error("This microphone sample rate is too low for live speech.");
    await ctx.audioWorklet.addModule("/static/pcm-capture.js");
    const capture = new AudioWorkletNode(ctx, "pcm-capture");
    const audio = { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: false };
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: { ...audio, echoCancellation: { exact: "all" } } });
    } catch (error) {
      if (error.name !== "OverconstrainedError") throw error;
      stream = await navigator.mediaDevices.getUserMedia({ audio });
    }
    const address = new URL(path, location.href);
    address.protocol = location.protocol === "https:" ? "wss:" : "ws:";
    websocket = new WebSocket(address);

    await new Promise((resolve, reject) => {
      let ready = false;
      const timeout = setTimeout(() => reject(new Error("Sarvam live speech did not connect. Try Record one turn.")), 8500);
      const fail = (message) => {
        clearTimeout(timeout);
        if (closed) return;
        if (ready) onEvent({ event: "error", message });
        else reject(new Error(message));
      };
      websocket.onclose = () => fail("Live microphone disconnected. Start it again or record one turn.");
      websocket.onerror = () => fail("Could not connect the live microphone. Try Record one turn.");
      websocket.onmessage = ({ data }) => {
        const event = JSON.parse(data);
        if (event.event === "error") {
          fail(event.message);
        } else if (event.event === "ready") {
          ready = true;
          clearTimeout(timeout);
          resolve();
        } else if (ready && !closed) {
          if (Number.isFinite(event.end_s) && audioClockStart !== undefined && event.end_s * 1000 <= audioMilliseconds + 100) {
            event.estimatedSpeechEndAt = audioClockStart + event.end_s * 1000;
          }
          onEvent(event);
        }
      };
    });

    capture.port.onmessage = ({ data }) => {
      if (closed || websocket.readyState !== WebSocket.OPEN) return;
      if (websocket.bufferedAmount > 64000) {
        onEvent({ event: "error", message: "Live speech could not keep up. Restart the microphone or record one turn." });
        return;
      }
      const frameDuration = data.byteLength / 32;
      audioClockStart ??= performance.now() - frameDuration;
      audioMilliseconds += frameDuration;
      websocket.send(muteCapture() ? new ArrayBuffer(data.byteLength) : data);
    };
    if (closed) {
      stream.getTracks().forEach((track) => track.stop());
      throw new Error("Live speech closed before the microphone was ready.");
    }
    await ctx.resume();
    ctx.createMediaStreamSource(stream).connect(capture).connect(ctx.destination);
    return { stop, ring: () => playRingback(ctx) };
  } catch (error) {
    stop();
    throw error;
  }
}

function playRingback(ctx) {
  const gain = ctx.createGain();
  gain.gain.value = 0;
  gain.connect(ctx.destination);
  const tones = [440, 480].map((frequency) => {
    const oscillator = ctx.createOscillator();
    oscillator.frequency.value = frequency;
    oscillator.connect(gain);
    oscillator.start();
    return oscillator;
  });
  const ring = () => {
    const time = ctx.currentTime;
    gain.gain.setValueAtTime(0, time);
    gain.gain.linearRampToValueAtTime(0.04, time + 0.02);
    gain.gain.setValueAtTime(0.04, time + 0.55);
    gain.gain.linearRampToValueAtTime(0, time + 0.57);
  };
  ring();
  const timer = setInterval(ring, 3000);
  return () => {
    clearInterval(timer);
    gain.disconnect();
    tones.forEach((oscillator) => oscillator.stop());
  };
}

const shortVoiceReplies = new Set([
  "hello", "hi", "namaste", "yes", "yes please", "no", "no thanks", "haan", "haan ji", "ji haan", "haji",
  "नमस्ते", "हाँ", "हां", "जी हाँ", "जी हां", "हाँ जी", "हां जी", "हाजी", "नहीं", "હાજી", "ஆம்", "ஆமாம்", "இல்லை",
]);

function shortVoiceReply(text) {
  return shortVoiceReplies.has(text.toLowerCase().replace(/\p{P}/gu, " ").trim().replace(/\s+/g, " "));
}

function speechWords(text) {
  return text.normalize("NFKC").toLowerCase().match(/[\p{L}\p{M}\p{N}]+/gu) || [];
}

function pickupGreeting(text) {
  return ["hello", "hi", "namaste", "नमस्ते", "வணக்கம்", "हेलो", "हैलो"].includes(speechWords(text)[0]);
}

function overlapsPlayback(text, reply, partial) {
  const words = speechWords(text);
  const spoken = new Set(speechWords(reply));
  const newWords = new Set(words.filter((word) => !spoken.has(word))).size;
  if (newWords === 0 || words.filter((word) => spoken.has(word)).length / words.length >= .8) return true;
  // Wait for real words during overlap. A distinct short answer can still interrupt.
  return partial && newWords < 2 && !shortVoiceReply(text);
}

function liveTurnWait(text, quickReply) {
  const normalized = text.toLowerCase().replace(/\p{P}/gu, " ").trim().replace(/\s+/g, " ");
  const invitation = /^(?:(?:हाँ|हां|हा|जी|haan|han|ha|ji|आप|aap) )*(?:बोलिए|बोलिये|बोलो|बताइए|बताइये|boliye|bolie|bolo|bataiye)$/.test(normalized);
  if (quickReply && (shortVoiceReply(text) || invitation)) return 140;
  const words = normalized.split(" ");
  const unfinished = ["and", "or", "but", "if", "for", "the", "of", "because", "और", "या", "लेकिन", "का", "की", "के", "मैं", "aur", "ka", "ki", "ke", "woh", "மற்றும்", "ஆனால்"];
  return unfinished.includes(words.at(-1)) ? 650 : 350;
}
