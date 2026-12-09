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
};
const recognitionType = window.SpeechRecognition || window.webkitSpeechRecognition;

function el(tag, text, className) {
  const element = document.createElement(tag);
  if (text !== undefined) element.textContent = text;
  if (className) element.className = className;
  return element;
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

function callSelected(call) {
  const changed = state.call?.id !== call.id || state.call?.locale !== call.locale;
  state.call = call;
  state.selected = call.retailer_id;
  if (changed) $("speech-language").value = call.locale;
  try { sessionStorage.setItem("marico-active-call", call.id); } catch (_error) { /* storage is optional */ }
}

function clearCall() {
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
    button.append(
      el("strong", retailer.name),
      el("small", retailer.id + " · " + retailer.city + " · " + retailer.language),
      el("small", retailer.reason, retailer.eligible ? "reason eligible" : "reason"),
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
    const label = el("div", message.role === "agent" ? "Assistant" : "Retailer", "message-label");
    if (message.source === "text") label.append(el("small", "Typed"));
    if (message.source?.endsWith("_audio")) label.append(el("small", "Microphone"));
    const body = el("p", message.text, "message-body");
    body.lang = message.locale;
    article.append(label, body);
    return article;
  }));
  transcript.scrollTop = transcript.scrollHeight;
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
  $("setup-title").hidden = !ringing;
  if (ringing) $("setup-title").textContent = "Waiting for an answer";
  $("setup-copy").textContent = ringing ? "Answer as the retailer to hear the assistant’s greeting." :
    selected && !selected.eligible ? selected.reason : "When the retailer answers, the assistant speaks first.";
  $("start-call").hidden = Boolean(call);
  $("start-call").disabled = locked || !selected?.eligible;
  $("answer-call").hidden = !ringing;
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
  $("exit-call").hidden = Boolean(connected || ringing || !call);
  $("exit-call").disabled = locked;
  $("voice-controls").hidden = !voiceMode || !call || ringing;
  $("speech-language-label").hidden = mode !== "browser" || !connected;
  $("speech-language").disabled = locked;
  $("mic").hidden = !connected;
  $("mic").disabled = state.busy || (mode === "browser" && !recognitionType);
  $("mic").textContent = recording ? "Stop and send" : "Start microphone";
  $("replay-audio").disabled = !call?.transcript?.some((item) => item.role === "agent") || locked;
  const pendingReadback = Boolean(call?.readback && !call.readback.acknowledged && connected);
  $("readback-area").hidden = !pendingReadback;
  $("readback-copy").textContent = voiceMode ? "Finish listening to the summary before confirming." :
    "Read the summary above before confirming.";
  $("acknowledge").hidden = voiceMode;
  $("acknowledge").disabled = locked;
  renderTranscript(call);
  renderBasket(call);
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
  }
}

async function acknowledge(token, channel) {
  callSelected(await post(callPath("/readback"), { token, channel }));
  render();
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

async function providerSpeak(message) {
  const response = await fetch(callPath("/audio/" + message.message_id), { signal: AbortSignal.timeout(21000) });
  if (!response.ok) {
    const payload = await response.json().catch(() => ({}));
    throw new Error(payload.error || "Voice playback failed.");
  }
  const url = URL.createObjectURL(await response.blob());
  const clip = new Audio(url);
  try {
    await new Promise((resolve, reject) => {
      const timeout = setTimeout(() => {
        clip.pause();
        reject(new Error("Voice playback timed out."));
      }, Math.max(45000, message.text.length * 120));
      clip.onended = () => { clearTimeout(timeout); resolve(); };
      clip.onerror = () => { clearTimeout(timeout); reject(new Error("The browser could not play this audio.")); };
      clip.play().catch(() => {
        clearTimeout(timeout);
        reject(new Error("Playback needs a browser gesture. Use Replay assistant."));
      });
    });
  } finally {
    URL.revokeObjectURL(url);
  }
}

async function speakLatest() {
  if (!state.call || state.call.mode === "text") return;
  const message = state.call.transcript.findLast((item) => item.role === "agent");
  if (!message) return;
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

async function sendText(text, source = "text", locale, weak = false) {
  callSelected(await submitTurn({
    ...turnFields(), text, source, speech_locale: locale, low_confidence: weak,
  }));
  render();
  await speakLatest();
  if (!activeCall()) await refreshQueue();
  await refreshRecent();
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

$("start-call").addEventListener("click", async () => {
  await run(async () => {
    const retailer = state.retailers.find((item) => item.id === state.selected);
    callSelected(await post("/api/calls", {
      contact_id: retailer.contact_id, at: $("clock").value, mode: $("mode").value,
    }));
    await refreshQueue();
    await refreshRecent();
  });
  if (state.call?.status === "ringing") $("answer-call").focus();
});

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

for (const id of ["no-answer", "hang-up"]) {
  $(id).addEventListener("click", () => run(async () => {
    callSelected(await post(callPath("/hang-up")));
    showVoice();
    await refreshQueue();
    await refreshRecent();
  }));
}
$("exit-call").addEventListener("click", () => {
  clearCall();
  renderQueue();
  render();
  const selected = $("retailers").querySelector('[aria-current="true"]');
  (selected || $("retailer-search")).focus();
});
$("acknowledge").addEventListener("click", () => run(() => acknowledge(state.call.readback.token, "read")));
$("replay-audio").addEventListener("click", () => run(speakLatest));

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
  if (state.recording) {
    if (state.recording.state === "recording") state.recording.stop();
    return;
  }
  if (state.recognition) {
    state.recognition.stop();
    return;
  }
  run(state.call.mode === "browser" ? startBrowserRecognition : startRecording);
});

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
  const local = $("mode").querySelector('[value="local"]');
  local.disabled = !state.config.local_configured;
  if (local.disabled) local.textContent = "Local voice · models needed";
  sarvam.disabled = !state.config.sarvam_configured;
  if (sarvam.disabled) sarvam.textContent = "Sarvam voice · key needed";
  if (!sarvam.disabled) $("mode").value = "sarvam";
  else if (!local.disabled) $("mode").value = "local";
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
