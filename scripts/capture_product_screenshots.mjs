// Capture the actual running API-mode product, never a reconstructed UI.
import { mkdirSync, writeFileSync } from "node:fs";
const base = "http://127.0.0.1:8765";
const output = "docs/assets/product/current";
mkdirSync(output, { recursive: true });
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
let target;
for (let attempt = 0; attempt < 120; attempt++) {
  try {
    target = (await (await fetch("http://127.0.0.1:9222/json/list")).json()).find(t => t.type === "page" && t.url.startsWith(base));
    if (target) break;
  } catch {}
  await sleep(250);
}
if (!target) throw Error("Browser target unavailable");
const ws = new WebSocket(target.webSocketDebuggerUrl);
await new Promise((resolve, reject) => {
  ws.addEventListener("open", resolve, { once: true });
  ws.addEventListener("error", reject, { once: true });
});
let sequence = 0;
const call = (method, params = {}) => new Promise((resolve, reject) => {
  const id = ++sequence;
  const listener = event => {
    const message = JSON.parse(event.data);
    if (message.id !== id) return;
    ws.removeEventListener("message", listener);
    message.error ? reject(Error(message.error.message)) : resolve(message.result);
  };
  ws.addEventListener("message", listener);
  ws.send(JSON.stringify({ id, method, params }));
});
const evaluate = async expression => {
  const result = await call("Runtime.evaluate", { expression, returnByValue: true, awaitPromise: true });
  if (result.exceptionDetails) throw Error(JSON.stringify(result.exceptionDetails));
  return result.result.value;
};
const wait = async (expression, label) => {
  for (let n = 0; n < 100; n++) {
    if (await evaluate(expression)) return;
    await sleep(250);
  }
  throw Error("Screen did not become ready: " + label);
};
const navigate = async (route, predicate) => {
  await evaluate("go(" + JSON.stringify(route) + "); true");
  await wait(predicate, route);
  await evaluate("document.fonts.ready.then(() => true)");
  await sleep(400);
};
const fontChecks = {};
const shot = async (name, check) => {
  await wait(check, name);
  await evaluate("document.fonts.ready.then(() => true)");
  const { root } = await call("DOM.getDocument");
  const { nodeId } = await call("DOM.querySelector", { nodeId: root.nodeId, selector: ".brand-subtitle" });
  if (!nodeId) throw Error("Chinese font probe missing");
  const { fonts } = await call("CSS.getPlatformFontsForNode", { nodeId });
  if (!fonts.some(f => /Noto Sans CJK/i.test(f.familyName) && f.glyphCount >= 5))
    throw Error("Chinese glyph coverage failed: " + JSON.stringify(fonts));
  fontChecks[name] = fonts;
  console.log(name + " actual Chinese glyph fonts: " + JSON.stringify(fonts));
  const { data } = await call("Page.captureScreenshot", { format: "png", fromSurface: true, captureBeyondViewport: false });
  const bytes = Buffer.from(data, "base64");
  if (bytes.length < 10000) throw Error("Screenshot unexpectedly small: " + name);
  writeFileSync(output + "/" + name + ".png", bytes);
  console.log(name + ": " + bytes.length + " bytes");
};
try {
  await call("Page.enable");
  await call("DOM.enable");
  await call("CSS.enable");
  await call("Emulation.setDeviceMetricsOverride", { width: 1680, height: 1050, deviceScaleFactor: 1, mobile: false });
  await wait("typeof go === 'function' && document.querySelector('#view') && !document.querySelector('#view').innerText.includes('正在加载')", "app");
  await navigate("agent", "!!document.querySelector('#aw-tool-list') && !!document.querySelector('#aw-chat-mount')");
  await shot("agent", "!!document.querySelector('#aw-telemetry') && !document.querySelector('#aw-telemetry').textContent.includes('正在获取')");
  await navigate("customers", "!!document.querySelector('[data-people-id]')");
  await evaluate("closeAgent(); true");
  await wait("!document.querySelector('#agent-sidecar').classList.contains('open')", "sidecar closed");
  await evaluate("document.querySelector('[data-people-id]').click(); true");
  await shot("customer-360", "!!document.querySelector('#people-open-growth') && document.querySelector('#people-detail').innerText.length > 100");
  await navigate("growthOps", "!!document.querySelector('[data-growth-tab=feedback]')");
  await evaluate("document.querySelector('[data-growth-tab=feedback]').click(); true");
  await shot("growth-operations", "!!document.querySelector('[data-growth-panel=feedback]:not([hidden])') && !document.querySelector('#agent-sidecar').classList.contains('open')");
  await navigate("evolution", "!!document.querySelector('#growth-evolution-analyze')");
  await shot("evolution", "!!document.querySelector('#growth-evolution-list') && !document.querySelector('#agent-sidecar').classList.contains('open')");
  writeFileSync(output + "/capture.json", JSON.stringify({
    source_commit: process.env.GITHUB_SHA || "local",
    mode: "api",
    data: "isolated PostgreSQL example workspace; no production customer data",
    viewport: [1680, 1050],
    rendered_chinese_fonts: fontChecks,
    pages: ["agent", "customer-360", "growth-operations", "evolution"]
  }, null, 2) + "\n");
} finally { ws.close(); }
