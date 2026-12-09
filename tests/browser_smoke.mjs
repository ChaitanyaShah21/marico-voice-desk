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
const env = { ...process.env };
delete env.SARVAM_API_KEY;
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
    const result = await command("Page.captureScreenshot", { format: "png" });
    await writeFile(path, Buffer.from(result.data, "base64"));
  };

  await command("Runtime.enable");
  await command("Page.enable");
  await command("Emulation.setDeviceMetricsOverride", { width: 1440, height: 960, deviceScaleFactor: 1, mobile: false });
  await command("Page.navigate", { url: base });
  await waitButton("start-call");
  assert.equal(await evaluate(get("call-title") + ".textContent"), "Friends Provisions");
  assert.equal(await evaluate(get("mode") + ".value"), models ? "local" : "text");
  if (!models) {
    await evaluate(get("open-rehearsal") + ".focus()");
    await click("open-rehearsal");
    assert.equal(await evaluate(get("rehearsal") + ".matches(':modal')"), true);
    await command("Input.dispatchKeyEvent", { type: "keyDown", key: "Escape", code: "Escape", windowsVirtualKeyCode: 27 });
    await waitFor(() => evaluate("!" + get("rehearsal") + ".open"), "rehearsal dialog dismissed");
    assert.equal(await evaluate("document.activeElement.id"), "open-rehearsal");
    if (process.env.MARICO_IDLE_SCREENSHOT) await screen(process.env.MARICO_IDLE_SCREENSHOT);
  }

  await click("start-call");
  await waitButton("answer-call");
  await click("answer-call");
  await waitButton("send");
  assert.match(await evaluate(get("transcript") + ".innerText"), /नमस्ते/);

  if (models && microphone) {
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
  if (!models || !microphone) await say("Haan ji");
  await say("Haan ji");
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
  if (!models) {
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
  if (!models) {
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
  const prefix = models && microphone ? "Browser local-voice smoke passed, including recorded microphone fixture." :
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
