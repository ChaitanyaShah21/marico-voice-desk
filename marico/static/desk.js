"use strict";

const $ = (id) => document.getElementById(id);
const cash = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 2 });
const statuses = {
  ringing: "Ringing", connected: "Connected", order_captured: "Order captured",
  wrong_contact: "Wrong contact", suppressed: "Opted out", escalated: "Escalated",
  callback_queued: "Callback queued", insight_recorded: "Insight captured",
  declined: "Declined", no_answer: "No answer", hangup: "Ended",
};
const modeNames = { text: "Transcript rehearsal", browser: "Browser voice", sarvam: "Sarvam voice", local: "Local voice" };
const fixtures = [
  ["End-to-end order", "R003", "15:30", "Start in Hindi. Order a dozen Parachute 500 ml, accept the Livon trial, then switch to English and change Parachute to 15. Read back and confirm ₹2,808."],
  ["Language switch", "R003", "15:30", "Build a draft in Hindi. Ask to switch to English and change the existing quantity."],
  ["Unavailable pack", "R064", "10:30", "Ask for Parachute Coconut Oil 200 ml. D007 has zero units and carries a stocked 500 ml alternative."],
  ["Complaint", "R039", "12:30", "Say the previous order arrived with a wrong quantity. Look for one human follow-up and zero orders."],
  ["Boxes vs. pieces", "R064", "10:30", "Ask for two boxes of Parachute 500 ml. Clarify the total as ten pieces."],
  ["Decline and callback", "R002", "17:05", "Decline the order and request a callback after 6 PM. Review the callback record."],
  ["Tamil preferred language", "R031", "12:30", "Answer the store verification in Tamil. Request five packs of Parachute 500 ml."],
  ["Do-not-call suppression", "R001", "15:30", "Show that the illustrative Sharma retailer is blocked at scheduling."],
];
const state = {
  config: null, retailers: [], selected: "R003", call: null, busy: false,
  recording: null, recognition: null, queueRequest: 0,
  live: null, liveError: "", sarvamPlayback: null, sarvamAck: null, sarvamHeardMessageId: null, timings: null,
};
const recognitionType = window.SpeechRecognition || window.webkitSpeechRecognition;

function el(tag, text, className) {
  const element = document.createElement(tag);
  if (text !== undefined) element.textContent = text;
  if (className) element.className = className;
  return element;
}

function initials(name = "") {
  const words = name.replace(/[^\p{L}\p{N} ]/gu, " ").split(/\s+/).filter(Boolean);
  return ((words[0]?.[0] || "") + (words[1]?.[0] || "")).toUpperCase() || "?";
}

function queueTag(retailer) {
  if (retailer.retry_call_id) return ["Practice retry available", "tag tag-blue"];
  const reason = retailer.reason || "";
  if (retailer.eligible) return [reason, "tag tag-green"];
  if (/call|opt|suppress|wrong/i.test(reason) && !/recent/i.test(reason)) return [reason, "tag tag-red"];
  if (/window|recent|retry|limit/i.test(reason)) return [reason, "tag tag-warm"];
  return [reason, "tag"];
}

function showNotice(message = "") {
  $("notice").textContent = message;
  $("notice").hidden = !message;
}

function showVoice(message = "") {
  $("voice-status").textContent = message;
  $("voice-status").hidden = !message;
}

async function api(path, options = {}) {
  const headers = options.body instanceof FormData ? {} : { "Content-Type": "application/json" };
  const response = await fetch(path, { ...options, headers });
  if (!response.ok) {
    const payload = await response.json().catch(() => ({}));
    const error = new Error(payload.error || "The simulator could not complete that request.");
    error.status = response.status;
    throw error;
  }
  return response.json();
}

function post(path, payload) {
  const body = payload instanceof FormData ? payload : JSON.stringify(payload || {});
  return api(path, { method: "POST", body });
}

function callPath(suffix = "") {
  return "/api/calls/" + encodeURIComponent(state.call.id) + suffix;
}

function activeCall() {
  return state.call && ["ringing", "connected"].includes(state.call.status);
}

function supportsLiveSpeech(mode) {
  return mode === "sarvam" && Boolean(window.AudioWorkletNode && window.AudioContext && navigator.mediaDevices?.getUserMedia);
}

function callSelected(call) {
  if (state.live && (state.live.callId !== call.id || !["ringing", "connected"].includes(call.status))) stopLiveSpeech();
  if (state.call?.id !== call.id) {
    state.liveError = "";
    state.sarvamHeardMessageId = null;
    state.timings = call.mode === "sarvam" ? { call_id: call.id, interruptions: 0, suppressed_transcripts: 0, capture_errors: 0, turns: [] } : null;
  }
  const changed = state.call?.id !== call.id || state.call?.locale !== call.locale;
  state.call = call;
  state.selected = call.retailer_id;
  if (changed) $("speech-language").value = call.locale;
  try { sessionStorage.setItem("marico-active-call", call.id); } catch (_error) { /* storage is optional */ }
}

function clearCall() {
  stopLiveSpeech();
  stopSarvamReply();
  state.sarvamHeardMessageId = null;
  state.liveError = "";
  state.timings = null;
  state.call = null;
  try { sessionStorage.removeItem("marico-active-call"); } catch (_error) { /* storage is optional */ }
  showVoice();
}

async function refreshQueue() {
  if (!$("clock").value) return;
  const request = ++state.queueRequest;
  const url = "/api/retailers?at=" + encodeURIComponent($("clock").value);
  const retailers = await api(url);
  if (request !== state.queueRequest) return;
  state.retailers = retailers;
  renderQueue();
  render();
}

async function refreshRecent() {
  const calls = await api("/api/calls");
  const items = calls.map((call) => {
    const button = el("button", call.store_name + " · " + (statuses[call.status] || call.status));
    button.type = "button";
    button.addEventListener("click", () => {
      if (activeCall() && state.call.id !== call.id) {
        showNotice("End the active call before opening another record.");
        return;
      }
      run(async () => {
        callSelected(await api("/api/calls/" + call.id));
        render();
      });
    });
    return button;
  });
  $("recent").replaceChildren(...(items.length ? items : [el("p", "No calls yet.", "empty-copy")]));
}

function renderQueue() {
  const term = $("retailer-search").value.trim().toLowerCase();
  const eligibleOnly = $("eligible-only").checked;
  const count = state.retailers.filter((retailer) => retailer.eligible).length;
  $("queue-count").textContent = count + " eligible · " + state.retailers.length + " total";
  const visible = state.retailers.filter((retailer) => {
    const haystack = [retailer.name, retailer.id, retailer.city, retailer.contact_id, retailer.language].join(" ").toLowerCase();
    return (!eligibleOnly || retailer.eligible) && haystack.includes(term);
  });
  const items = visible.map((retailer) => {
    const button = el("button", undefined, "queue-item");
    button.type = "button";
    button.dataset.retailer = retailer.id;
    button.setAttribute("aria-current", String(retailer.id === state.selected));
    const [tagText, tagClass] = queueTag(retailer);
    const avatar = el("span", initials(retailer.name), "avatar");
    avatar.setAttribute("aria-hidden", "true");
    button.append(
      avatar,
      el("strong", retailer.name),
      el("small", retailer.id + " · " + retailer.city + " · " + retailer.language),
      el("span", tagText, tagClass),
    );
    return button;
  });
  $("retailers").replaceChildren(...(items.length ? items : [el("p", "No retailers match your filters.", "queue-empty")]));
}

function renderTranscript(call) {
  const transcript = $("transcript");
  const messages = call?.transcript || [];
  const callId = call?.id || "";
  if (transcript.dataset.callId !== callId || transcript.childElementCount > messages.length) {
    transcript.replaceChildren();
    transcript.dataset.callId = callId;
  }
  const added = messages.slice(transcript.childElementCount);
  if (!added.length) return;
  transcript.append(...added.map((message) => {
    const article = el("article", undefined, "message");
    article.dataset.role = message.role;
    const agent = message.role === "agent";
    const avatar = el("span", agent ? "M" : initials(call.store_name), agent ? "avatar avatar-agent" : "avatar");
    avatar.setAttribute("aria-hidden", "true");
    const label = el("div", undefined, "message-label");
    label.append(el("b", agent ? "Assistant" : "Retailer"));
    if (message.source === "text") label.append(el("small", "Typed"));
    if (message.source?.endsWith("_audio")) label.append(el("small", "Microphone"));
    const body = el("p", message.text, "message-body");
    body.lang = message.locale;
    const content = el("div", undefined, "message-content");
    content.append(label, body);
    article.append(avatar, content);
    return article;
  }));
  transcript.scrollTop = transcript.scrollHeight;
}

function renderSteps(call) {
  const order = ["verify", "permission", "shop", "readback", "done"];
  let current = -1;
  let stopped = false;
  if (call && call.status !== "ringing") {
    if (call.order || ["callback_queued", "escalated", "insight_recorded"].includes(call.status)) current = 5;
    else if (call.status !== "connected") { current = 4; stopped = true; }
    else if (call.readback) current = 3;
    else current = Math.max(0, order.indexOf(call.phase));
  }
  $("call-steps").querySelectorAll("li").forEach((item, index) => {
    let value = index < current ? "complete" : index === current ? "current" : "upcoming";
    if (stopped && index === 4) value = "stopped";
    item.dataset.state = value;
    if (value === "current") item.setAttribute("aria-current", "step"); else item.removeAttribute("aria-current");
  });
  $("call-steps").hidden = !call;
}

function renderBasket(call) {
  const lines = call?.lines || [];
  const rows = lines.map((line) => {
    const row = el("tr", undefined, "basket-row");
    const product = el("th");
    product.scope = "row";
    product.append(
      el("strong", line.name + " " + line.pack_size),
      el("small", line.sku + " · " + line.quantity + " × " + cash.format(line.unit_billing_price_inr)),
    );
    row.append(product, el("td", cash.format(line.line_value_inr), "line-price"));
    return row;
  });
  if (!rows.length) {
    const row = el("tr");
    const empty = el("td", "No items added.", "empty-copy");
    empty.colSpan = 2;
    row.append(empty);
    rows.push(row);
  }
  $("basket").replaceChildren(...rows);
  const basketMeta = call?.order ? ["Confirmed", call.distributor_id] :
    call ? ["Distributor " + call.distributor_id, "billing prices"] : ["Distributor billing prices"];
  const overLimit = call?.budget_inr != null && call.total_inr > call.budget_inr;
  if (call?.status === "connected") {
    if (call.commercial_hold) basketMeta.push("Condition pending");
    if (call.budget_pending) basketMeta.push("Budget pending");
    else if (call.budget_inr != null) {
      basketMeta.push(cash.format(call.budget_inr) + (overLimit ? " limit exceeded" : " limit"));
    }
  }
  $("basket-meta").textContent = basketMeta.join(" · ");
  $("basket-meta").classList.toggle("attention", call?.status === "connected" &&
    Boolean(call.commercial_hold || call.budget_pending || overLimit));
  $("basket-count").textContent = lines.length + (lines.length === 1 ? " item" : " items");
  $("order-total").textContent = cash.format(call?.total_inr || 0);
  $("receipt").hidden = !call?.order;
  if (call?.order) {
    $("receipt-id").textContent = call.order.order_id;
    $("download-order").href = callPath("/order?download=1");
  }
  const outcomes = (call?.tasks || []).map((task) => {
    const row = el("div", undefined, "task-row");
    const label = { callback: "Callback", human: "Human follow-up", insight: "Demand insight" }[task.kind];
    const due = task.due_at ? task.due_at.slice(0, 16).replace("T", " ") + " IST" : task.detail;
    row.append(el("strong", label), el("small", due), el("small", task.id + " · " + task.status));
    return row;
  });
  if (!outcomes.length && call?.outcome && !call.order) {
    outcomes.push(el("p", statuses[call.outcome], "empty-copy"));
  }
  $("task-panel").hidden = !outcomes.length;
  $("outcomes").replaceChildren(...outcomes);
}

function render() {
  const call = state.call;
  const selected = state.retailers.find((retailer) => retailer.id === state.selected);
  const ringing = call?.status === "ringing";
  const connected = call?.status === "connected";
  const name = call?.store_name || selected?.name || "Select a retailer";
  const mode = call?.mode || $("mode").value;
  const voiceMode = mode !== "text";
  const recording = Boolean(state.recording || state.recognition);
  const liveSupported = supportsLiveSpeech(mode);
  const locked = state.busy || recording;
  $("call-title").textContent = name;
  $("call-context").textContent = call ?
    [call.retailer_id, call.distributor_id, modeNames[mode]].join(" · ") :
    selected ? [selected.id, selected.distributor_id, selected.language, selected.window + " IST"].join(" · ") :
      "Choose a synthetic contact from the queue.";
  const label = call ? statuses[call.status] : "Ready";
  if ($("call-status").textContent !== label) $("call-status").textContent = label;
  $("call-status").dataset.status = call?.status || "ready";
  $("setup-area").hidden = Boolean(call && !ringing);
  const brief = selected && !call ? [
    ["City", selected.city], ["Language", selected.language], ["Calling window", selected.window + " IST"],
    ["Distributor", selected.distributor_id], ["Contact", selected.contact_id],
    ["Status", selected.retry_call_id ? "Practice retry available" : selected.reason],
  ] : [];
  $("retailer-brief").replaceChildren(...brief.flatMap(([term, value]) => {
    const wrap = el("div");
    wrap.append(el("dt", term), el("dd", value));
    return [wrap];
  }));
  $("retailer-brief").hidden = !brief.length;
  $("setup-title").hidden = !ringing;
  if (ringing) $("setup-title").textContent = "Waiting for an answer";
  if (ringing && state.live?.ready) {
    $("setup-copy").textContent = "Microphone on. Say hello to pick up.";
  } else if (ringing) {
    $("setup-copy").textContent = state.live ? "Getting the microphone ready…" :
      (state.liveError || "Answer as the retailer to hear the assistant’s greeting.");
  } else if (selected?.retry_call_id) {
    $("setup-copy").textContent = "Start a fresh practice call with this retailer.";
  } else if (selected && !selected.eligible) {
    $("setup-copy").textContent = selected.reason;
  } else {
    $("setup-copy").textContent = liveSupported ? "Place the call, allow your microphone and say hello to answer." :
      "When the retailer answers, the assistant speaks first.";
  }
  $("start-call").hidden = Boolean(call);
  $("start-call").textContent = selected?.retry_call_id ? "Rehearse again" : "Place simulated call";
  $("start-call").disabled = locked || !(selected?.eligible || selected?.retry_call_id);
  $("answer-call").hidden = !ringing || Boolean(state.live);
  $("answer-call").disabled = locked;
  $("no-answer").hidden = !ringing;
  $("no-answer").disabled = locked;
  $("clock").disabled = activeCall() || locked;
  $("mode").disabled = activeCall() || locked;
  $("transcript").hidden = !call || ringing;
  $("composer").hidden = !call || ringing;
  $("turn-form").hidden = !connected;
  $("utterance-label").textContent = voiceMode ? "Type a fallback reply" : "Retailer’s words";
  $("utterance").disabled = !connected || locked;
  $("send").disabled = !connected || locked;
  $("hang-up").hidden = !connected;
  $("hang-up").disabled = locked;
  $("retry-call").hidden = call?.status !== "hangup";
  $("retry-call").disabled = locked;
  $("exit-call").hidden = Boolean(connected || ringing || !call);
  $("exit-call").disabled = locked;
  $("voice-controls").hidden = !voiceMode || !call || ringing;
  $("headset-label").hidden = !connected || !liveSupported;
  $("speech-language-label").hidden = mode !== "browser" || !connected;
  $("speech-language").disabled = locked;
  $("mic").hidden = !connected;
  $("mic").disabled = (state.busy && !state.live) || (liveSupported && recording) || (mode === "browser" && !recognitionType);
  $("mic").textContent = liveSupported ? (state.live ? "Stop live microphone" : "Start live microphone") :
    (recording ? "Stop and send" : "Start microphone");
  $("clip-mic").hidden = !connected || !liveSupported || Boolean(state.live);
  $("clip-mic").disabled = state.busy || !window.MediaRecorder;
  $("clip-mic").textContent = state.recording ? "Stop and send" : "Record one turn";
  $("replay-audio").disabled = !call?.transcript?.some((item) => item.role === "agent") || locked;
  const pendingReadback = Boolean(call?.readback && !call.readback.acknowledged && connected);
  $("readback-area").hidden = !pendingReadback;
  $("readback-copy").textContent = voiceMode ? "Finish listening to the summary before confirming." :
    "Read the summary above before confirming.";
  $("acknowledge").hidden = voiceMode;
  $("acknowledge").disabled = locked;
  renderSteps(call);
  renderTranscript(call);
  renderBasket(call);
  renderVoiceTimings();
}

function measure(record, key, start, end = performance.now()) {
  if (Number.isFinite(start) && start <= end) record[key] = Math.round(end - start);
}

function renderVoiceTimings() {
  const report = state.timings;
  $("voice-timing-panel").hidden = !report;
  if (!report) return;
  const rows = [];
  const row = (label, value) => rows.push(el("dt", label), el("dd", value));
  for (const [key, label] of [["microphone_ready_ms", "Microphone setup"], ["pickup_to_audio_ms", "Pickup to first audio"]]) {
    if (report[key] != null) row(label, report[key] + " ms");
  }
  for (const [key, label] of [
    ["speech_end_to_final_ms", "Speech end to transcript (estimate)"],
    ["final_to_submit_ms", "Transcript to send"],
    ["dialogue_http_ms", "Order service round trip"],
    ["reply_to_audio_ms", "Playback request to first audio"],
    ["speech_end_to_audio_ms", "Speech end to first audio (estimate)"],
  ]) {
    const values = report.turns.map((turn) => turn[key]).filter(Number.isFinite).sort((a, b) => a - b);
    if (!values.length) continue;
    const quantile = (fraction) => values[Math.ceil(fraction * values.length) - 1];
    row(label, `${quantile(.5)} ms median, ${quantile(.95)} ms p95 · ${values.length} samples`);
  }
  row("Interruptions / microphone errors", `${report.interruptions} / ${report.capture_errors}`);
  if (report.suppressed_transcripts) row("Playback transcripts ignored", report.suppressed_transcripts);
  $("voice-timing-rows").replaceChildren(...rows);
}

async function run(operation) {
  if (state.busy) return;
  state.busy = true;
  showNotice();
  render();
  try {
    await operation();
  } catch (error) {
    showNotice(error.message);
    if (error.status === 409 && state.call) {
      try { callSelected(await api(callPath())); } catch (_ignored) { /* keep the last known record */ }
    }
  } finally {
    state.busy = false;
    render();
    answerFromVoice();
    submitNextLiveTurn();
  }
}

async function acknowledge(token, channel) {
  const call = await post(callPath("/readback"), { token, channel });
  if (state.call?.id === call.id && state.call.version <= call.version) {
    callSelected(call);
    render();
  }
}

function browserSpeak(message) {
  return new Promise((resolve, reject) => {
    if (!("speechSynthesis" in window) || !("SpeechSynthesisUtterance" in window)) {
      reject(new Error("Browser speech playback is unavailable."));
      return;
    }
    const phrase = new SpeechSynthesisUtterance(message.text);
    phrase.lang = message.locale;
    phrase.rate = 0.94;
    const voices = speechSynthesis.getVoices();
    const voice = voices.find((item) => item.lang.toLowerCase() === phrase.lang.toLowerCase()) ||
      voices.find((item) => item.lang.slice(0, 2) === phrase.lang.slice(0, 2));
    if (voices.length && !voice) {
      reject(new Error("Install a browser voice for " + message.locale + " or choose the Sarvam call mode."));
      return;
    }
    if (voice) phrase.voice = voice;
    const timeout = setTimeout(() => {
      speechSynthesis.cancel();
      reject(new Error("Browser speech playback timed out."));
    }, Math.max(45000, message.text.length * 120));
    phrase.onend = () => { clearTimeout(timeout); resolve(); };
    phrase.onerror = () => { clearTimeout(timeout); reject(new Error("Browser speech playback failed.")); };
    speechSynthesis.speak(phrase);
  });
}

async function providerSpeak(message, { signal, stream = false, onPlaying } = {}) {
  let url = callPath("/audio/" + message.message_id);
  if (stream) {
    url += "?stream=1";
  } else {
    const timeout = AbortSignal.timeout(21000);
    const response = await fetch(url, { signal: signal ? AbortSignal.any([signal, timeout]) : timeout });
    if (!response.ok) {
      const payload = await response.json().catch(() => ({}));
      throw new Error(payload.error || "Voice playback failed.");
    }
    url = URL.createObjectURL(await response.blob());
  }
  const clip = new Audio(url);
  try {
    await new Promise((resolve, reject) => {
      const abort = () => finish(signal.reason);
      const timeout = setTimeout(() => finish(new Error("Voice playback timed out.")), Math.max(45000, message.text.length * 120));
      function finish(error) {
        clearTimeout(timeout);
        signal?.removeEventListener("abort", abort);
        clip.onended = null;
        clip.onerror = null;
        clip.onplaying = null;
        if (error) reject(error);
        else resolve();
      }
      clip.onended = () => finish();
      clip.onerror = () => finish(new Error("The browser could not play this audio. Try Replay assistant."));
      clip.onplaying = () => { clip.onplaying = null; onPlaying?.(); };
      if (signal?.aborted) {
        abort();
        return;
      }
      signal?.addEventListener("abort", abort, { once: true });
      clip.play().catch(() => finish(new Error("Playback was unavailable. Use Replay assistant.")));
    });
  } finally {
    clip.pause();
    clip.removeAttribute("src");
    clip.load();
    if (!stream) URL.revokeObjectURL(url);
  }
}

function finishSarvamPlayback(playback) {
  if (state.sarvamPlayback !== playback) return;
  state.sarvamPlayback = null;
  if (playback.audible && state.live) {
    state.live.echoUntil = performance.now() + 250;
    state.live.lastPlaybackText = playback.text;
  }
}

function stopSarvamReply() {
  if (!state.sarvamPlayback) return;
  const playback = state.sarvamPlayback;
  finishSarvamPlayback(playback);
  playback.abort();
}

function playSarvamReply(message, replay, marks) {
  if (!replay && state.live && (state.live.heardMessage !== undefined || state.live.queue.length)) return;
  stopSarvamReply();
  const callId = state.call.id;
  const playback = new AbortController();
  playback.text = message.text;
  const requestedAt = performance.now();
  state.sarvamPlayback = playback;
  showVoice(state.live && !$("headset").checked ? "Assistant speaking. The microphone resumes after this reply." : "Assistant speaking…");
  const onPlaying = () => {
    if (state.sarvamPlayback !== playback || state.call?.id !== callId) return;
    playback.audible = true;
    if (!state.timings || !marks) return;
    const now = performance.now();
    if (marks.pickupAt !== undefined) measure(state.timings, "pickup_to_audio_ms", marks.pickupAt, now);
    if (marks.sample) {
      measure(marks.sample, "reply_to_audio_ms", requestedAt, now);
      measure(marks.sample, "speech_end_to_audio_ms", marks.speechEndAt, now);
      measure(marks.sample, "final_to_audio_ms", marks.finalAt, now);
    }
    renderVoiceTimings();
  };
  // The confirmation gate uses a fully downloaded clip. A cut-off stream cannot unlock an order.
  void providerSpeak(message, { signal: playback.signal, stream: !replay && !message.readback_token, onPlaying }).then(async () => {
    if (state.sarvamPlayback !== playback || state.call?.id !== callId) return;
    finishSarvamPlayback(playback);
    state.sarvamHeardMessageId = message.message_id;
    if (message.readback_token && state.call.readback?.token === message.readback_token && !state.call.readback.acknowledged) {
      const ack = acknowledge(message.readback_token, "played");
      state.sarvamAck = ack;
      try { await ack; }
      finally { if (state.sarvamAck === ack) state.sarvamAck = null; }
    }
    if (!state.live?.speaking && !state.sarvamPlayback) showVoice(state.live ? "Live microphone on" : "");
  }).catch((error) => {
    if (playback.signal.aborted) return;
    finishSarvamPlayback(playback);
    if (state.call?.id === callId) showVoice(error.message || "Playback failed. Try Replay assistant.");
  });
}

async function speakLatest(replay = false, marks = null) {
  if (!state.call || state.call.mode === "text") return;
  const message = state.call.transcript.findLast((item) => item.role === "agent");
  if (!message) return;
  if (state.call.mode === "sarvam") {
    playSarvamReply(message, replay, marks);
    return;
  }
  showVoice("Assistant speaking…");
  try {
    if (state.call.mode === "browser") await browserSpeak(message);
    else await providerSpeak(message);
    if (message.readback_token && state.call.readback?.token === message.readback_token &&
        !state.call.readback.acknowledged) {
      await acknowledge(message.readback_token, "played");
    }
    showVoice();
  } catch (error) {
    showVoice(error.message || "Playback failed. Try Replay assistant.");
  }
}

function turnFields() {
  return { request_id: crypto.randomUUID(), version: state.call.version };
}

async function submitTurn(payload) {
  const path = callPath("/turns");
  try {
    return await post(path, payload);
  } catch (error) {
    if (!(error instanceof TypeError)) throw error;
    return post(path, payload);
  }
}

async function sendText(text, source = "text", locale, weak = false, heardMessageId = null, marks = null) {
  if (state.call.mode === "sarvam") {
    if (source === "text" && state.live) {
      clearTimeout(state.live.timer);
      state.live.ignoreUntilStart ||= state.live.heardMessage !== undefined;
      state.live.fragments = [];
      state.live.queue = [];
      state.live.speaking = false;
      state.live.segment = null;
      state.live.heardMessage = undefined;
      showLiveCaption();
    }
    stopSarvamReply();
    if (state.sarvamAck) await state.sarvamAck;
  }
  const payload = { ...turnFields(), text, source, speech_locale: locale, low_confidence: weak };
  if (source === "sarvam_audio") payload.heard_message_id = heardMessageId;
  const submittedAt = performance.now();
  if (marks) measure(marks.sample, "final_to_submit_ms", marks.finalAt, submittedAt);
  callSelected(await submitTurn(payload));
  if (marks) measure(marks.sample, "dialogue_http_ms", submittedAt);
  render();
  await speakLatest(false, marks);
  if (!activeCall()) await Promise.all([refreshQueue(), refreshRecent()]);
}

function showLiveCaption(text = "") {
  $("live-caption").textContent = text;
  $("live-caption").hidden = !text;
}

function stopLiveSpeech() {
  const live = state.live;
  state.live = null;
  stopRinging(live);
  clearTimeout(live?.timer);
  live?.stop?.();
  showLiveCaption();
}

function stopRinging(live) {
  if (!live) return;
  clearTimeout(live.ringTimer);
  live.stopRing?.();
  live.stopRing = null;
}

function answerFromVoice() {
  const live = state.live;
  if (state.busy || state.call?.status !== "ringing" || live?.pickupAt === undefined) return;
  const pickupAt = live.pickupAt;
  live.pickupAt = undefined;
  void run(async () => {
    try {
      callSelected(await post(callPath("/answer")));
      render();
      await speakLatest(false, { pickupAt });
      await refreshRecent();
    } catch (error) {
      stopLiveSpeech();
      state.liveError = "Voice pickup was interrupted. Use Answer as retailer to continue.";
      throw error;
    }
  });
}

function submitNextLiveTurn() {
  const live = state.live;
  if (!live?.queue.length || state.busy || state.call?.status !== "connected" || state.call.id !== live.callId) return;
  const { text, language, heardMessage, marks } = live.queue.shift();
  if (state.timings.turns.length < 100) state.timings.turns.push(marks.sample);
  void run(() => sendText(text, "sarvam_audio", typeof language === "string" ? language : undefined, false, heardMessage, marks));
}

function settleLiveTurn(live) {
  clearTimeout(live.timer);
  if (live.speaking) return;
  if (!live.fragments.length) {
    live.timer = setTimeout(() => {
      if (state.live !== live) return;
      live.heardMessage = undefined;
      showLiveCaption();
      showVoice("I didn’t catch that. Speak again or replay the assistant.");
    }, 2500);
    return;
  }
  const text = live.fragments.map((part) => part.text).join(" ");
  const quickReply = ["verify", "permission"].includes(state.call.phase) && !state.call.readback;
  const wait = liveTurnWait(text, quickReply);
  // A restart shortly after the recognizer finalizes a fragment still belongs to the same utterance.
  live.timer = setTimeout(() => {
    if (state.live !== live) return;
    const final = live.fragments.at(-1);
    const { language, finalAt, estimatedSpeechEndAt } = final;
    const speechEndAt = estimatedSpeechEndAt >= (live.vadStartAt ?? 0) - 500 ? estimatedSpeechEndAt : undefined;
    const heardMessage = live.heardMessage ?? null;
    live.fragments = [];
    live.heardMessage = undefined;
    showLiveCaption();
    if (text.length > 650) {
      showVoice("I caught a long reply. Could you say the main request again in a shorter sentence?");
      return;
    }
    if (live.queue.length >= 4) {
      stopLiveSpeech();
      showVoice("The live microphone fell behind. Try recording one turn.");
      render();
      return;
    }
    const sample = { grace_ms: wait };
    measure(sample, "speech_end_to_final_ms", speechEndAt, finalAt);
    measure(sample, "vad_end_to_final_ms", live.vadEndAt, finalAt);
    live.queue.push({ text, language, heardMessage, marks: { sample, finalAt, speechEndAt } });
    submitNextLiveTurn();
  }, wait);
}

async function startLiveSpeech() {
  const live = { callId: state.call.id, queue: [], fragments: [], speaking: false, stop: null };
  const startedAt = performance.now();
  state.live = live;
  state.liveError = "";
  render();
  showVoice("Connecting the live microphone…");
  const overlappingReply = () => state.sarvamPlayback?.audible ? state.sarvamPlayback.text :
    performance.now() < (live.echoUntil ?? 0) ? live.lastPlaybackText : "";
  const muteCapture = () => !$("headset").checked && Boolean(overlappingReply());
  try {
    const controls = await openLiveMicrophone(callPath("/live-speech"), (event) => {
      if (state.live !== live) return;
      const kind = event.event;
      if (kind === "error") {
        state.timings.capture_errors++;
        stopLiveSpeech();
        state.liveError = event.message;
        showVoice(event.message);
        render();
        return;
      }
      if (state.call.status === "ringing") {
        if (kind === "transcript.final" || kind === "transcript.empty") live.discardPickupTail = false;
        if (!live.pickupRequested && ["transcript.partial", "transcript.final"].includes(kind) && pickupGreeting(event.text)) {
          live.pickupRequested = true;
          state.timings.pickup_signal = kind === "transcript.partial" ? "greeting_partial" : "transcript_final";
          live.discardPickupTail = kind === "transcript.partial";
          live.pickupAt = performance.now();
          stopRinging(live);
          answerFromVoice();
        }
        return;
      }
      if (live.discardPickupTail) {
        if (kind === "transcript.final" || kind === "transcript.empty") live.discardPickupTail = false;
        if (kind !== "vad.speech_start") return;
        live.discardPickupTail = false;
      }
      if (live.ignoreUntilStart && event.event !== "vad.speech_start" && event.event !== "error") return;
      switch (kind) {
        case "vad.speech_start":
          live.ignoreUntilStart = false;
          live.segment = { blocked: muteCapture(), reply: overlappingReply() };
          if (live.segment.blocked) break;
          clearTimeout(live.timer);
          if (live.heardMessage === undefined) live.heardMessage = state.sarvamHeardMessageId;
          live.speaking = true;
          live.vadStartAt = performance.now();
          live.vadEndAt = undefined;
          showLiveCaption();
          if (!live.segment.reply) showVoice("Listening…");
          break;
        case "vad.speech_end":
          if (!live.segment || live.segment.blocked) break;
          live.speaking = false;
          live.vadEndAt = performance.now();
          if (!state.sarvamPlayback?.audible) showVoice("Recognizing speech…");
          settleLiveTurn(live);
          break;
        case "transcript.partial":
        case "transcript.final": {
          const segment = live.segment;
          if (!segment) break;
          const partial = kind === "transcript.partial";
          if (!partial) live.segment = null;
          if (segment.blocked || (segment.reply && overlapsPlayback(event.text, segment.reply, partial))) {
            if (!partial) {
              state.timings.suppressed_transcripts++;
              renderVoiceTimings();
              if (!segment.blocked && !live.fragments.length) {
                clearTimeout(live.timer);
                live.speaking = false;
                live.heardMessage = undefined;
                showLiveCaption();
              }
            }
            break;
          }
          if (state.sarvamPlayback) {
            if (state.sarvamPlayback.audible) state.timings.interruptions++;
            stopSarvamReply();
            renderVoiceTimings();
          }
          showLiveCaption(event.text);
          if (partial) {
            showVoice("Listening…");
            break;
          }
          live.speaking = false;
          live.fragments.push({ ...event, finalAt: performance.now() });
          settleLiveTurn(live);
          break;
        }
        case "transcript.empty":
          if (!live.segment) break;
          if (live.segment.blocked) {
            live.segment = null;
            break;
          }
          live.segment = null;
          live.speaking = false;
          if (live.fragments.length) {
            settleLiveTurn(live);
            break;
          }
          clearTimeout(live.timer);
          live.heardMessage = undefined;
          showLiveCaption();
          if (!state.sarvamPlayback?.audible) showVoice("I didn’t catch that. Speak again or replay the assistant.");
          break;
      }
    }, muteCapture);
    if (state.live !== live) {
      controls.stop();
      return;
    }
    live.stop = controls.stop;
    live.ready = true;
    measure(state.timings, "microphone_ready_ms", startedAt);
    if (state.call.status === "ringing" && !live.pickupRequested) {
      live.stopRing = controls.ring();
      live.ringTimer = setTimeout(() => {
        if (state.live === live && state.call.status === "ringing") void run(endCall);
      }, 25000);
    }
    showVoice("Live microphone on");
    render();
  } catch (error) {
    if (state.live !== live) return;
    stopLiveSpeech();
    state.timings.capture_errors++;
    state.liveError = error.message || "Could not start live speech.";
    showVoice(state.liveError);
  }
}

async function startRecording() {
  if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
    showVoice("Microphone recording needs a supported browser at localhost.");
    return;
  }
  const stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1 } });
  try {
    const formats = ["audio/webm;codecs=opus", "audio/ogg;codecs=opus", "audio/mp4"];
    const mime = formats.find((item) => MediaRecorder.isTypeSupported(item));
    const recorder = new MediaRecorder(stream, mime ? { mimeType: mime } : {});
    const chunks = [];
    const timeout = setTimeout(() => {
      if (recorder.state === "recording") recorder.stop();
    }, 24000);
    recorder.ondataavailable = (event) => { if (event.data.size) chunks.push(event.data); };
    recorder.onerror = () => showVoice("Recording failed. Try the microphone again.");
    recorder.onstop = () => {
      clearTimeout(timeout);
      stream.getTracks().forEach((track) => track.stop());
      state.recording = null;
      const audio = new Blob(chunks, { type: recorder.mimeType || mime || "audio/webm" });
      if (audio.size < 500) {
        showVoice("No usable audio recorded. Try speaking for a moment before sending.");
        render();
        return;
      }
      run(async () => {
        showVoice("Recognizing speech…");
        const payload = new FormData();
        for (const [field, value] of Object.entries(turnFields())) payload.append(field, value);
        payload.append("audio", audio, "retailer-turn");
        try {
          callSelected(await submitTurn(payload));
        } finally {
          showVoice();
        }
        render();
        await speakLatest();
        if (!activeCall()) await refreshQueue();
        await refreshRecent();
      });
    };
    state.recording = recorder;
    recorder.start();
    showVoice("Listening. Speak one short turn.");
  } catch (error) {
    stream.getTracks().forEach((track) => track.stop());
    state.recording = null;
    throw error;
  }
}

function startBrowserRecognition() {
  if (!recognitionType) return;
  const recognition = new recognitionType();
  recognition.lang = $("speech-language").value;
  recognition.continuous = false;
  recognition.interimResults = false;
  recognition.maxAlternatives = 2;
  let result = null;
  recognition.onresult = (event) => {
    const alternatives = event.results[event.resultIndex];
    const top = alternatives[0];
    if (!top?.transcript.trim()) return;
    const low = top.confidence > 0 && top.confidence < 0.55;
    result = { text: top.transcript, low };
  };
  recognition.onerror = (event) => showVoice("Browser microphone recognition failed (" + event.error + ").");
  recognition.onend = () => {
    state.recognition = null;
    render();
    if (result) run(() => sendText(result.text, "browser_audio", recognition.lang, result.low));
    else if ($("voice-status").textContent.startsWith("Listening")) showVoice("No speech recognized. Try again.");
  };
  state.recognition = recognition;
  try {
    recognition.start();
    showVoice("Listening. Speak one short turn.");
  } catch (error) {
    state.recognition = null;
    throw error;
  }
}

function changeModeDescription() {
  const mode = $("mode").value;
  if (mode === "browser" && !recognitionType) showNotice("This browser has no speech recognizer. Use a supported browser, transcript rehearsal, or Sarvam voice.");
  else if (mode === "browser") showNotice("Browser voice uses your browser’s speech service and the simulator’s local dialogue rules.");
  else if (mode === "sarvam") showNotice("Place the call, allow your microphone and say hello to answer. The microphone stays on between turns.");
  else showNotice();
}

$("retailers").addEventListener("click", (event) => {
  const button = event.target.closest("[data-retailer]");
  if (!button) return;
  if (activeCall() || state.busy) {
    showNotice("End the active call before selecting another retailer.");
    return;
  }
  clearCall();
  state.selected = button.dataset.retailer;
  for (const item of $("retailers").querySelectorAll("[data-retailer]")) {
    item.setAttribute("aria-current", String(item === button));
  }
  showNotice();
  render();
});

$("retailer-search").addEventListener("input", renderQueue);
$("eligible-only").addEventListener("change", renderQueue);
$("clock").addEventListener("change", () => refreshQueue().catch((error) => showNotice(error.message)));
$("mode").addEventListener("change", () => { changeModeDescription(); render(); });

async function placeCall(retryOf) {
  await run(async () => {
    const retailer = state.retailers.find((item) => item.id === state.selected);
    callSelected(await post("/api/calls", {
      contact_id: retailer.contact_id, at: $("clock").value, mode: $("mode").value,
      retry_of: retryOf ?? retailer.retry_call_id,
    }));
    if (supportsLiveSpeech(state.call.mode) && state.call.status === "ringing") await startLiveSpeech();
    await Promise.all([refreshQueue(), refreshRecent()]);
  });
  if (state.call?.status === "ringing" && !$("answer-call").hidden) $("answer-call").focus();
}

$("start-call").addEventListener("click", () => placeCall());
$("retry-call").addEventListener("click", () => placeCall(state.call.id));

$("answer-call").addEventListener("click", async () => {
  await run(async () => {
    callSelected(await post(callPath("/answer")));
    render();
    await speakLatest();
    await refreshRecent();
  });
  if (state.call?.status === "connected") {
    const mic = $("mic");
    (mic.hidden || mic.disabled ? $("utterance") : mic).focus();
  }
});

async function endCall() {
  stopLiveSpeech();
  stopSarvamReply();
  callSelected(await post(callPath("/hang-up")));
  showVoice();
  await Promise.all([refreshQueue(), refreshRecent()]);
}

for (const id of ["no-answer", "hang-up"]) {
  $(id).addEventListener("click", () => run(endCall));
}
$("exit-call").addEventListener("click", () => {
  clearCall();
  renderQueue();
  render();
  const selected = $("retailers").querySelector('[aria-current="true"]');
  (selected || $("retailer-search")).focus();
});
$("acknowledge").addEventListener("click", () => run(() => acknowledge(state.call.readback.token, "read")));
$("replay-audio").addEventListener("click", () => run(() => speakLatest(true)));
$("download-voice-timings").addEventListener("click", () => {
  if (!state.timings) return;
  const url = URL.createObjectURL(new Blob([JSON.stringify(state.timings, null, 2)], { type: "application/json" }));
  const link = el("a");
  link.href = url;
  link.download = "voice-desk-timings.json";
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});

$("turn-form").addEventListener("submit", (event) => {
  event.preventDefault();
  const text = $("utterance").value.trim();
  if (!text) return;
  run(async () => {
    await sendText(text);
    $("utterance").value = "";
    if (activeCall()) requestAnimationFrame(() => $("utterance").focus());
  });
});

$("mic").addEventListener("click", () => {
  if (state.live) {
    stopLiveSpeech();
    showVoice();
    render();
    return;
  }
  if (state.recording) {
    if (state.recording.state === "recording") state.recording.stop();
    return;
  }
  if (state.recognition) {
    state.recognition.stop();
    return;
  }
  if (supportsLiveSpeech(state.call.mode)) run(startLiveSpeech);
  else run(state.call.mode === "browser" ? startBrowserRecognition : startRecording);
});

$("clip-mic").addEventListener("click", () => {
  if (state.recording) {
    if (state.recording.state === "recording") state.recording.stop();
    return;
  }
  stopSarvamReply();
  run(startRecording);
});

window.addEventListener("pagehide", () => { stopLiveSpeech(); stopSarvamReply(); });

$("open-rehearsal").addEventListener("click", () => $("rehearsal").showModal());
$("fixture-list").replaceChildren(...fixtures.map(([title, id, time, detail]) => {
  const button = el("button", undefined, "fixture");
  button.type = "button";
  button.append(el("strong", title), el("small", detail));
  button.addEventListener("click", () => {
    $("rehearsal").close();
    if (activeCall()) {
      showNotice("End the active call before loading a rehearsal.");
      return;
    }
    run(async () => {
      clearCall();
      state.selected = id;
      $("retailer-search").value = id;
      $("eligible-only").checked = false;
      $("clock").value = state.config.snapshot + "T" + time;
      await refreshQueue();
      showNotice(detail);
    });
  });
  return button;
}));

async function load() {
  state.config = await api("/api/config");
  $("workbook-info").textContent = state.config.retailer_count + " retailers · " + state.config.sku_count +
    " SKUs · Stock snapshot " + state.config.snapshot;
  $("clock").value = state.config.clock;
  const sarvam = $("mode").querySelector('[value="sarvam"]');
  sarvam.disabled = !state.config.sarvam_configured;
  if (sarvam.disabled) sarvam.textContent = "Sarvam voice · key needed";
  if (!sarvam.disabled) $("mode").value = "sarvam";
  try {
    const id = sessionStorage.getItem("marico-active-call");
    if (id) callSelected(await api("/api/calls/" + encodeURIComponent(id)));
  } catch (_error) { clearCall(); }
  await Promise.all([refreshQueue(), refreshRecent()]);
  const cases = await api("/api/scenarios");
  $("workbook-cases").replaceChildren(...cases.map((scenario) => {
    const entry = el("article", undefined, "workbook-case");
    entry.append(el("strong", scenario.Scenario_ID + " · " + scenario.Scenario_Name),
      el("p", scenario.Retailer_Statement_or_Setup), el("p", scenario.Pass_Criteria));
    return entry;
  }));
}

load().catch((error) => showNotice(error.message));
