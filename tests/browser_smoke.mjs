/* Verify the actual browser console, app API, and persisted receipt on localhost. */
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { mkdtemp, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { setTimeout as delay } from "node:timers/promises";

const profile = await mkdtemp(join(tmpdir(), "marico-browser-"));
const port = process.env.MARICO_SMOKE_PORT || "18765";
const base = "http://127.0.0.1:" + port;
const chromeBinary = process.env.CHROMIUM || "chromium";
const python = process.env.PYTHON || "python3";
const models = process.env.MARICO_SMOKE_MODELS;
const microphone = process.env.MARICO_SMOKE_MICROPHONE;
const sarvam = process.env.MARICO_SMOKE_SARVAM === "1";
const liveSarvam = sarvam && microphone;
const env = { ...process.env };
if (!sarvam) env.SARVAM_API_KEY = "";
delete env.MARICO_LOCAL_MODELS;
const appArgs = ["app.py", "--port", port, "--db", join(profile, "demo.sqlite3")];
if (models) appArgs.push("--local-models", models);
const server = spawn(python, appArgs, {
  env, stdio: ["ignore", "ignore", "pipe"],
});
let serverErrors = "";
server.stderr.on("data", (value) => { serverErrors += value; });
const chromeArgs = [
  "--headless", "--no-sandbox", "--disable-gpu", "--disable-dev-shm-usage",
  "--mute-audio",
  "--remote-debugging-pipe", "--user-data-dir=" + join(profile, "chrome"),
];
if (microphone) chromeArgs.push(
  "--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream",
  "--autoplay-policy=no-user-gesture-required", "--use-file-for-fake-audio-capture=" + microphone + "%noloop",
);
const chrome = spawn(chromeBinary, chromeArgs, { stdio: ["ignore", "ignore", "pipe", "pipe", "pipe"] });
let chromeErrors = "";
chrome.stderr.on("data", (value) => { chromeErrors += value; });

let buffer = "";
let serial = 0;
const pending = new Map();
const javascriptErrors = [];
chrome.stdio[4].setEncoding("utf8");
chrome.stdio[4].on("data", (chunk) => {
  const parts = (buffer + chunk).split("\0");
  buffer = parts.pop();
  for (const part of parts) {
    if (!part) continue;
    const message = JSON.parse(part);
    if (message.method === "Runtime.exceptionThrown") javascriptErrors.push(message.params.exceptionDetails);
    const waiter = pending.get(message.id);
    if (!waiter) continue;
    clearTimeout(waiter.timer);
    pending.delete(message.id);
    if (message.error) waiter.reject(new Error(message.error.message));
    else waiter.resolve(message.result);
  }
});

function cdp(method, params = {}, sessionId) {
  return new Promise((resolve, reject) => {
    const id = ++serial;
    const timer = setTimeout(() => reject(new Error("CDP timeout on " + method)), 15000);
    pending.set(id, { resolve, reject, timer });
    chrome.stdio[3].write(JSON.stringify({ id, method, params, sessionId }) + "\0");
  });
}

async function waitFor(check, label) {
  for (let tries = 0; tries < 530; tries++) {
    try { if (await check()) return; } catch (_ignored) { /* polling until service/element is ready */ }
    await delay(75);
  }
  throw new Error("Timed out waiting for " + label);
}

try {
  await waitFor(async () => (await fetch(base + "/api/config")).ok, "local Flask server");
  const { targetId } = await cdp("Target.createTarget", { url: "about:blank" });
  const { sessionId } = await cdp("Target.attachToTarget", { targetId, flatten: true });
  const command = (name, args) => cdp(name, args, sessionId);
  const evaluate = async (expression) => {
    const { result, exceptionDetails } = await command("Runtime.evaluate", {
      expression, returnByValue: true, awaitPromise: true,
    });
    if (exceptionDetails) throw new Error(exceptionDetails.exception?.description || exceptionDetails.text);
    return result.value;
  };
  const click = (id) => evaluate("document.getElementById(" + JSON.stringify(id) + ").click()");
  const get = (id) => "document.getElementById(" + JSON.stringify(id) + ")";
  const canClick = (id) => evaluate("!" + get(id) + ".hidden && !" + get(id) + ".disabled");
  const waitButton = (id) => waitFor(() => canClick(id), id);
  const screen = async (path) => {
    await evaluate("window.scrollTo(0, 0); new Promise(requestAnimationFrame)");
    const result = await command("Page.captureScreenshot", { format: "png" });
    await writeFile(path, Buffer.from(result.data, "base64"));
  };

  await command("Runtime.enable");
  await command("Page.enable");
  await command("Emulation.setDeviceMetricsOverride", { width: 1440, height: 960, deviceScaleFactor: 1, mobile: false });
  await command("Page.navigate", { url: base });
  await waitButton("start-call");
  assert.equal(await evaluate(get("call-title") + ".textContent"), "Friends Provisions");
  assert.equal(await evaluate(get("mode") + ".value"), sarvam ? "sarvam" : "text");
  assert.deepEqual(await evaluate(`Array.from(${get("mode")}.options, option => option.value)`), ["text", "sarvam"]);
  if (!models && !sarvam) {
    await evaluate(get("open-rehearsal") + ".focus()");
    await click("open-rehearsal");
    assert.equal(await evaluate(get("rehearsal") + ".matches(':modal')"), true);
    await command("Input.dispatchKeyEvent", { type: "keyDown", key: "Escape", code: "Escape", windowsVirtualKeyCode: 27 });
    await waitFor(() => evaluate("!" + get("rehearsal") + ".open"), "rehearsal dialog dismissed");
    assert.equal(await evaluate("document.activeElement.id"), "open-rehearsal");
    if (process.env.MARICO_IDLE_SCREENSHOT) await screen(process.env.MARICO_IDLE_SCREENSHOT);
  }

  if (liveSarvam) {
    await evaluate(`(() => {
      const open = openLiveMicrophone;
      window.openLiveMicrophone = (path, onEvent, muteCapture) => {
        window.sarvamTestEvent = onEvent;
        window.sarvamCaptureMuted = muteCapture;
        return open(path, onEvent, muteCapture);
      };
    })()`);
  }
  if (models) {
    await evaluate(`run(async () => {
      const retailer = state.retailers.find(item => item.id === state.selected);
      callSelected(await post('/api/calls', {contact_id: retailer.contact_id, mode: 'local', at: $('clock').value}));
    })`);
  } else await click("start-call");
  if (liveSarvam) {
    await waitFor(() => evaluate("state.call?.status === 'connected'"), "voice pickup without answering by button");
    assert.equal(await evaluate(get("answer-call") + ".hidden"), true);
    assert.equal(await evaluate(get("mic") + ".textContent"), "Stop live microphone");
  } else {
    await waitButton("answer-call");
    await click("answer-call");
  }
  await waitButton("send");
  assert.match(await evaluate(get("transcript") + ".innerText"), /नमस्ते/);
  if (!models && !sarvam) {
    const firstCall = await evaluate("state.call.id");
    await click("hang-up");
    await waitButton("retry-call");
    await click("exit-call");
    await waitButton("start-call");
    assert.equal(await evaluate(get("start-call") + ".textContent"), "Rehearse again");
    await click("start-call");
    await waitButton("answer-call");
    assert.notEqual(await evaluate("state.call.id"), firstCall);
    await click("answer-call");
    await waitButton("send");
  }

  if (liveSarvam) {
    await waitFor(() => evaluate("Boolean(state.sarvamPlayback?.audible)"), "greeting playing with speaker protection");
    assert.equal(await evaluate("window.sarvamCaptureMuted()"), true);
    await evaluate(`(() => {
      window.sarvamTestEvent({event: 'vad.speech_start'});
      window.sarvamTestEvent({event: 'transcript.partial', text: 'नमस्ते मैं Marico का', language: 'hi-IN'});
      window.sarvamTestEvent({event: 'vad.speech_end'});
      window.sarvamTestEvent({event: 'transcript.final', text: 'कुछ ऐसा जो मैंने नहीं कहा', language: 'hi-IN'});
    })()`);
    assert.equal(await evaluate("Boolean(state.sarvamPlayback?.audible)"), true);
    assert.equal(await evaluate("state.timings.suppressed_transcripts"), 1);
    assert.equal(await evaluate(get("transcript") + ".childElementCount"), 1);
    await evaluate(get("headset") + ".checked = true");
    await waitFor(() => evaluate("state.sarvamHeardMessageId === state.call.transcript.at(-1).message_id"), "completed greeting");
    if (process.env.MARICO_SMOKE_SARVAM_LIVE_IDENTITY !== "1") {
      await evaluate(`(() => {
        window.sarvamTestEvent({event: 'vad.speech_start'});
        window.sarvamTestEvent({event: 'vad.speech_end'});
        window.sarvamTestEvent({event: 'transcript.final', text: 'जी हाँ।', language: 'hi-IN'});
      })()`);
    }
    await waitFor(() => evaluate("state.call.phase === 'permission'"), "Sarvam identity turn");
    assert.match(await evaluate(get("transcript") + ".innerText"), /Microphone/);
    assert.match(await evaluate(get("transcript") + ".lastElementChild.innerText"), /क्या अभी/,
      await evaluate(get("transcript") + ".innerText"));
    await evaluate(`(() => {
      window.sarvamTestEvent({event: 'vad.speech_start'});
      window.sarvamTestEvent({event: 'vad.speech_end'});
      window.sarvamTestEvent({event: 'transcript.final', text: 'मैं Friends Provisions का order', language: 'hi-IN'});
    })()`);
    await delay(100);
    assert.equal(await evaluate(get("transcript") + ".childElementCount"), 3);
    await evaluate(`(() => {
      window.sarvamTestEvent({event: 'vad.speech_start'});
      window.sarvamTestEvent({event: 'vad.speech_end'});
      window.sarvamTestEvent({event: 'transcript.final', text: 'संभालता हूँ।', language: 'hi-IN'});
    })()`);
    await waitFor(async () => (await evaluate(get("transcript") + ".childElementCount")) === 5, "joined identity reply");
    assert.equal(await evaluate("state.call.phase"), "permission");
    assert.match(await evaluate(get("transcript") + ".children[3].innerText"), /Friends Provisions का order संभालता हूँ/);
    assert.equal(await evaluate("state.call.tasks.length + state.call.lines.length"), 0);
  } else if (models && microphone) {
    let reply;
    for (let attempt = 0; attempt < 2; attempt++) {
      await waitButton("mic");
      const before = await evaluate(get("transcript") + ".childElementCount");
      await click("mic");
      await waitFor(() => evaluate(get("mic") + ".textContent === 'Stop and send'"), "active microphone");
      // Keep the short Hindi fixture within the recognizer's locale-hinted interval.
      await delay(1450);
      await click("mic");
      await waitFor(async () => (await evaluate(get("transcript") + ".childElementCount")) === before + 2, "recognized audio");
      reply = await evaluate(get("transcript") + ".lastElementChild.innerText");
      if (/क्या अभी/.test(reply)) break;
    }
    assert.match(reply, /क्या अभी/, await evaluate(get("transcript") + ".innerText"));
  }

  async function say(content) {
    await waitButton("send");
    const before = await evaluate(get("transcript") + ".childElementCount");
    await evaluate(get("utterance") + ".value = " + JSON.stringify(content));
    await click("send");
    await waitFor(async () => (await evaluate(get("transcript") + ".childElementCount")) === before + 2, content);
  }
  if ((!sarvam && !models) || !microphone) await say("Haan ji");
  if (liveSarvam) {
    assert.notEqual(await evaluate("state.sarvamHeardMessageId"), await evaluate("state.call.transcript.at(-1).message_id"));
    await evaluate(`(() => {
      window.sarvamTestEvent({event: 'vad.speech_start'});
      window.sarvamTestEvent({event: 'vad.speech_end'});
      window.sarvamTestEvent({event: 'transcript.final', text: 'हां हां बोलिए।', language: 'hi-IN'});
    })()`);
    await waitFor(() => evaluate("state.call.phase === 'shop'"), "short live permission reply");
  } else {
    await say("Haan ji");
  }
  if (sarvam && microphone) {
    const before = await evaluate(get("transcript") + ".childElementCount");
    await evaluate(`(() => {
      window.sarvamTestEvent({event: 'vad.speech_start'});
      window.sarvamTestEvent({event: 'vad.speech_end'});
      window.sarvamTestEvent({event: 'transcript.final', text: 'मैं Marico Set Wet का order संभालता हूँ।', language: 'hi-IN'});
    })()`);
    await waitFor(async () => (await evaluate(get("transcript") + ".childElementCount")) === before + 2, "identity continuation");
    assert.match(await evaluate(get("transcript") + ".lastElementChild.innerText"), /किस सामान का स्टॉक कम/);
    assert.equal(await evaluate("state.call.tasks.length + state.call.lines.length"), 0);
  }
  await evaluate(`(() => {
    const original = window.fetch;
    window.fetch = async (url, options) => {
      const result = await original(url, options);
      if (options?.method === "POST" && String(url).endsWith("/turns")) {
        window.fetch = original;
        throw new TypeError("Injected response loss");
      }
      return result;
    };
  })()`);
  await say("Parachute 500 ml ka stock kam hai");
  if (!models && !sarvam) {
    await say("Send ten Parachute 500 ml if you can deliver tomorrow");
    assert.match(await evaluate(get("basket-meta") + ".innerText"), /Condition pending/);
    assert.equal(await evaluate(get("basket-count") + ".innerText"), "0 items");
    await say("Continue without that condition");
    assert.doesNotMatch(await evaluate(get("basket-meta") + ".innerText"), /Condition pending/);
  }
  await say("500 ml ke ek darjan de dijiye");
  await say("Haan ji");
  await say("Actually, make the Parachute 500 ml 15 pieces");
  assert.match(await evaluate(get("basket") + ".innerText"), /P001 · 15 ×/);
  assert.match(await evaluate(get("basket") + ".innerText"), /P013 · 2 ×/);
  assert.match(await evaluate(get("order-total") + ".innerText"), /2,808/);
  if (process.env.MARICO_DRAFT_SCREENSHOT) await screen(process.env.MARICO_DRAFT_SCREENSHOT);
  if (sarvam && microphone) {
    await waitFor(() => evaluate("Boolean(state.sarvamPlayback)"), "Sarvam read-back playback");
    await waitFor(() => evaluate("Boolean(state.sarvamPlayback?.audible)"), "read-back playback started");
    await evaluate(`(() => {
      window.sarvamTestEvent({event: 'vad.speech_start'});
      window.sarvamTestEvent({event: 'transcript.partial', text: state.sarvamPlayback.text, language: 'hi-IN'});
    })()`);
    assert.equal(await evaluate("Boolean(state.sarvamPlayback?.audible)"), true);
    await evaluate("window.sarvamTestEvent({event: 'transcript.partial', text: 'Wait please', language: 'en-IN'})");
    assert.equal(await evaluate("state.sarvamPlayback"), null);
    assert.equal(await evaluate("state.call.readback.acknowledged"), false);
    const before = await evaluate(get("transcript") + ".childElementCount");
    await evaluate(`(() => {
      window.sarvamTestEvent({event: 'vad.speech_end'});
      window.sarvamTestEvent({event: 'transcript.final', text: 'Yes, place the order.', language: 'en-IN'});
    })()`);
    await waitFor(async () => (await evaluate(get("transcript") + ".childElementCount")) === before + 2, "interrupted confirmation");
    assert.equal(await evaluate(get("receipt") + ".hidden"), true);
  }
  if (!models && !sarvam) {
    await say("My maximum budget is 700 rupees");
    assert.match(await evaluate(get("basket-meta") + ".innerText"), /700.*limit exceeded/);
    assert.equal(await evaluate(get("readback-area") + ".hidden"), true);
    await say("My maximum budget is 3000 rupees");
    assert.match(await evaluate(get("basket-meta") + ".innerText"), /3,000.*limit/);
    await say("Yes, place the order");
    assert.equal(await evaluate(get("receipt") + ".hidden"), true);
    await waitButton("acknowledge");
    await click("acknowledge");
  }
  await waitFor(() => evaluate(get("readback-area") + ".hidden"), "summary acknowledgement");
  await say("Yes, place the order");
  await waitButton("exit-call");
  const receipt = await evaluate("fetch(" + get("download-order") + ".href).then(response => response.json())");
  assert.equal(receipt.order_value_inr, 2808);
  assert.equal(receipt.confirmation_status, "confirmed");
  assert.equal(receipt.integration_status, "captured_in_simulator");
  if (liveSarvam) {
    const metrics = await evaluate("state.timings");
    assert.ok(metrics.microphone_ready_ms >= 0);
    assert.ok(metrics.pickup_to_audio_ms >= 0);
    assert.ok(metrics.turns.length >= 3);
    assert.ok(metrics.turns.some((turn) => turn.dialogue_http_ms >= 0 && turn.final_to_submit_ms >= 0));
    assert.ok(metrics.turns.some((turn) => turn.grace_ms === 140));
    assert.ok(metrics.interruptions >= 1);
    if (process.env.MARICO_SMOKE_TIMINGS) await writeFile(process.env.MARICO_SMOKE_TIMINGS, JSON.stringify(metrics, null, 2) + "\n");
  }
  if (process.env.MARICO_RECEIPT) {
    await writeFile(process.env.MARICO_RECEIPT, JSON.stringify(receipt, null, 2) + "\n");
  }

  if (process.env.MARICO_SCREENSHOT) await screen(process.env.MARICO_SCREENSHOT);
  for (const width of [1024, 768, 390, 320]) {
    await command("Emulation.setDeviceMetricsOverride", { width, height: 844, deviceScaleFactor: 1, mobile: width < 600 });
    await delay(100);
    const fits = await evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth && innerWidth <= " + width);
    assert.equal(fits, true, `Workspace should fit ${width} px`);
    if (width === 390 && process.env.MARICO_MOBILE_SCREENSHOT) await screen(process.env.MARICO_MOBILE_SCREENSHOT);
  }
  await click("exit-call");
  assert.equal(await evaluate("document.activeElement.dataset.retailer"), "R003");
  assert.deepEqual(javascriptErrors, []);
  const prefix = liveSarvam ? "Browser Sarvam smoke passed with voice pickup, a generated microphone input, an injected read-back interruption and latency metrics." :
    sarvam ? "Browser Sarvam voice smoke passed." :
    models && microphone ? "Browser local-voice smoke passed, including recorded microphone fixture." :
      "Browser transcript smoke passed.";
  console.log(prefix + " Queue → Hindi call → two products → English correction → read-back → ₹2,808 receipt. Layout fits at 1024, 768, 390 and 320 px.");
} catch (error) {
  console.error(error);
  console.error("Flask log:", serverErrors.slice(-3000));
  console.error("Chromium log:", chromeErrors.slice(-1800));
  process.exitCode = 1;
} finally {
  chrome.kill();
  server.kill();
  await delay(350);
  await rm(profile, { recursive: true, force: true });
}
