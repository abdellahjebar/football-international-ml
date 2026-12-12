// Captures the real Prédicteur for the film: the empty screen, the prediction of Spain – France, then the Elo hovered.
// Usage, from docs/demo, with the project running (docker compose up --build):
//   node capture/predicteur.mjs [base-url]
// Writes assets/film/*.png and rects.json. Captures are as tall as the page, so the film can scroll them.
import { writeFileSync } from "node:fs";
import { session } from "./lib.mjs";

const BASE = process.argv[2] ?? "http://localhost:8080";
const s = await session({ base: BASE, out: "assets/film" });

// The smallest element matching the selector whose text contains the words: its box, in page pixels.
async function find(selector, words) {
  return s.evaluate(`(() => {
    const words = ${JSON.stringify(words)};
    const found = [...document.querySelectorAll(${JSON.stringify(selector)})]
      .filter((e) => words === null || e.textContent.includes(words))
      .sort((a, b) => a.textContent.length - b.textContent.length)[0];
    if (!found) throw new Error("no " + words);
    const b = found.getBoundingClientRect();
    return { x: b.x + scrollX, y: b.y + scrollY, w: b.width, h: b.height };
  })()`);
}
// Makes the viewport as tall as the page, plus a margin of empty page below it: every element is on screen, and the
// film can scroll the last card to the middle of the screen.
async function fullHeight() {
  const height = (await s.evaluate("Math.ceil(document.documentElement.scrollHeight)")) + 400;
  await s.send("Emulation.setDeviceMetricsOverride", { width: 1440, height, deviceScaleFactor: 2, mobile: false });
  await s.settle(300);
  return height;
}
async function capture(name, boxes) {
  const height = await fullHeight();
  await s.shot(name);
  s.rects[name].height = height;
  for (const [key, [selector, words]] of Object.entries(boxes)) s.rects[name][key] = await find(selector, words);
}
async function hover(box) {
  await s.send("Input.dispatchMouseEvent", { type: "mouseMoved", x: box.x + box.w / 2, y: box.y + box.h / 2 });
  await s.settle(500);
}

// 1. The screen as it opens.
await s.go("/");
await s.evaluate("new Promise((r) => { const t = setInterval(() => { if (document.querySelector('form button[type=submit]:not([disabled])')) { clearInterval(t); r(); } }, 100); })");
await capture("p0-vide", {
  exemple: ["button", "Espagne – France"],
  formulaire: ["form", "Compétition"],
});

// 2. Spain – France, picked from the examples: the prediction and what weighs in it.
await s.click(await s.mark("button", "Espagne – France", "exemple"));
await s.evaluate("new Promise((r) => { const t = setInterval(() => { if (document.body.textContent.includes('Ce qui pèse')) { clearInterval(t); r(); } }, 100); })");
await s.settle(1500);
const RESULT = {
  titre: ["article h2", "Spain"],
  probabilites: ["section", "Le plus probable"],
  barre: ["section .h-11", null],
  effets: ["figure", "Ce qui pèse"],
  elo: ["figure li", "Elo"],
};
await capture("p1-prediction", RESULT);

// 3. The cursor on the Elo bar: its detail for the three outcomes.
await hover(s.rects["p1-prediction"].elo);
await capture("p2-elo", RESULT);

s.save();
// The film reads the boxes from a script: compositions load no data over the network.
writeFileSync("assets/film/rects.js", `window.FILM_RECTS = ${JSON.stringify(s.rects)};
`);
s.close();
