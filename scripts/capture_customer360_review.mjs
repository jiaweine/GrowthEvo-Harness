// Capture the actual running API-mode product, never a reconstructed UI.
import { mkdirSync, writeFileSync } from "node:fs";
const base = "http://127.0.0.1:8765";
const output = "docs/assets/product/customer360-review";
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
  await wait("typeof go === 'function' && !!document.querySelector('#view')", "app");
  await navigate("customers", "!!document.querySelector('[data-people-id]')");
  await evaluate("closeAgent(); document.querySelector('[data-people-id]').click(); true");
  await shot("customer360-desktop", "document.querySelectorAll('.people-chart-day').length===14 && !!document.querySelector('#people-edit')");
  await call("Emulation.setDeviceMetricsOverride", { width: 390, height: 844, deviceScaleFactor: 1, mobile: true });
  await evaluate("document.querySelector('#people-back').click(); true");
  await sleep(600);
  await shot("customer360-mobile-directory", "getComputedStyle(document.querySelector('.people-directory')).display!=='none' && getComputedStyle(document.querySelector('.people-detail')).display==='none' && document.querySelector('.sidebar').getBoundingClientRect().right<=1");
  await evaluate("document.querySelector('[data-people-id]').click(); true");
  await sleep(350);
  await shot("customer360-mobile-detail", "document.querySelectorAll('.people-chart-day').length===14 && getComputedStyle(document.querySelector('.people-detail')).display!=='none' && getComputedStyle(document.querySelector('.people-directory-header')).display==='none'");
  await call("Page.navigate",{url:"http://127.0.0.1:8766/#customers"});
  await wait("location.port==='8766' && !!document.querySelector('#people-search') && document.querySelectorAll('[data-people-id]').length===12", "explicit demo directory");
  await evaluate("closeAgent(); document.querySelector('[data-people-id]').click(); true");
  await shot("customer360-mobile-demo", "document.querySelectorAll('.people-chart-day').length===14 && !document.querySelector('#people-edit') && document.querySelector('#people-message').textContent.includes('模拟记录')");
  await call("Emulation.setDeviceMetricsOverride", { width: 1680, height: 1050, deviceScaleFactor: 1, mobile: false });
  await evaluate("closeAgent(); true");
  await sleep(600);
  await shot("customer360-desktop-demo", "document.querySelectorAll('.people-chart-day').length===14 && document.querySelector('#people-detail').textContent.includes('USD')");
  writeFileSync(output + "/capture.json", JSON.stringify({source_commit:process.env.GITHUB_SHA, mode:"api and explicit demo", rendered_chinese_fonts:fontChecks, viewports:{desktop:[1680,1050],mobile_web:[390,844]}, note:"actual Chromium capture; native app not rendered; synthetic example data"},null,2)+"\n");
} finally { ws.close(); }
