// Drives a headless Edge over the Chrome DevTools Protocol to capture the real application, state by state.
// Each capture is a 1440x900 page at 2x; element boxes (CSS px) are kept in rects.json for the camera and the cursor.
import { spawn } from "node:child_process";
import { mkdirSync, writeFileSync } from "node:fs";

export const W = 1440;
export const H = 900;
const EDGE = process.env.EDGE ?? "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe";
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

export async function session({ base, out }) {
  mkdirSync(out, { recursive: true });
  const port = 9300 + Math.floor(Math.random() * 500);
  const browser = spawn(EDGE, ["--headless=new", "--disable-gpu", "--hide-scrollbars", `--remote-debugging-port=${port}`,
    `--user-data-dir=${process.env.TEMP ?? "/tmp"}/demo-capture-${port}`, `--window-size=${W},${H}`, "about:blank"], { stdio: "ignore" });

  let targets;
  for (let i = 0; i < 50 && !targets; i++) {
    try { targets = await (await fetch(`http://127.0.0.1:${port}/json`)).json(); } catch { await sleep(200); }
  }
  const ws = new WebSocket(targets.find((t) => t.type === "page").webSocketDebuggerUrl);
  await new Promise((r) => ws.addEventListener("open", r));
  let id = 0;
  const pending = new Map();
  const waiting = [];
  ws.addEventListener("message", (e) => {
    const m = JSON.parse(e.data);
    if (pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); }
    for (const w of waiting.filter((x) => x.method === m.method)) { waiting.splice(waiting.indexOf(w), 1); w.resolve(m.params); }
  });
  const once = (method) => new Promise((resolve) => waiting.push({ method, resolve }));
  const send = (method, params = {}) => new Promise((r) => { pending.set(++id, r); ws.send(JSON.stringify({ id, method, params })); });
  const evaluate = async (expression) => {
    const r = await send("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true });
    if (r.result?.exceptionDetails) throw new Error(`${expression}\n${JSON.stringify(r.result.exceptionDetails)}`);
    return r.result?.result?.value;
  };
  // Runs a function in the page with the given arguments: values travel as arguments, never inside the code.
  const call = async (fn, ...args) => {
    const page = await send("Runtime.evaluate", { expression: "globalThis" });
    const r = await send("Runtime.callFunctionOn", { functionDeclaration: fn.toString(), objectId: page.result.result.objectId,
      arguments: args.map((value) => ({ value })), awaitPromise: true, returnByValue: true });
    if (r.result?.exceptionDetails) throw new Error(`${fn.name}(${JSON.stringify(args)})\n${JSON.stringify(r.result.exceptionDetails)}`);
    return r.result?.result?.value;
  };

  await send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-reduced-motion", value: "reduce" }] });
  await send("Emulation.setDeviceMetricsOverride", { width: W, height: H, deviceScaleFactor: 2, mobile: false });
  await send("Page.enable");

  const rects = {};
  const settle = (ms = 450) => evaluate(`new Promise((r) => setTimeout(r, ${ms}))`);
  const loaded = () => evaluate("new Promise((r) => document.readyState === 'complete' ? r() : addEventListener('load', () => r()))");

  async function go(path, root = base) {
    await send("Page.navigate", { url: root + path });
    await loaded();
    await evaluate("document.fonts.ready.then(() => true)");
    await settle();
  }
  async function box(selector) {
    return call(function box(sel) {
      const el = document.querySelector(sel);
      if (!el) throw new Error(`missing ${sel}`);
      const b = el.getBoundingClientRect();
      return { x: b.x, y: b.y, w: b.width, h: b.height };
    }, selector);
  }
  async function shot(name, selectors = {}) {
    const png = await send("Page.captureScreenshot", { format: "png" });
    writeFileSync(`${out}/${name}.png`, Buffer.from(png.result.data, "base64"));
    rects[name] = { url: await evaluate("location.host + location.pathname + location.search") };
    for (const [key, sel] of Object.entries(selectors)) rects[name][key] = await box(sel);
    console.log("ok", name);
  }
  async function click(selector) {
    const b = await box(selector);
    for (const type of ["mousePressed", "mouseReleased"]) {
      await send("Input.dispatchMouseEvent", { type, x: b.x + b.w / 2, y: b.y + b.h / 2, button: "left", clickCount: 1 });
    }
  }
  // Marks the first element matching the selector whose text contains the given words, so it can be clicked or measured.
  async function mark(selector, text, markId) {
    await call(function mark(sel, words, id) {
      const el = [...document.querySelectorAll(sel)].find((e) => e.textContent.includes(words));
      if (!el) throw new Error(`no ${sel} with ${words}`);
      el.id = id;
      el.scrollIntoView({ block: "nearest" });
    }, selector, text, markId);
    return `#${markId}`;
  }
  const type = (text) => send("Input.insertText", { text });
  function save(extra = {}) {
    writeFileSync(`${out}/rects.json`, JSON.stringify({ viewport: { w: W, h: H, scale: 2 }, rects, ...extra }, null, 2));
  }
  function close() {
    ws.close();
    browser.kill();
  }
  return { send, evaluate, settle, go, box, shot, click, mark, type, save, close, rects };
}
