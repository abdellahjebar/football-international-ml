// Captures the dashboard's model tab and the API documentation, and keeps the API's real answer for Spain – France.
// Usage, from docs/demo, with the project running (docker compose up --build), after capture/predicteur.mjs:
//   node capture/services.mjs [dashboard-url] [api-url]
// Adds to assets/film: the captures, their boxes in rects.js, and the API answer in api.js.
import { readFileSync, writeFileSync } from "node:fs";
import { session } from "./lib.mjs";

const DASHBOARD = process.argv[2] ?? "http://localhost:8501";
const API = process.argv[3] ?? "http://localhost:8000";
const OUT = "assets/film";
const s = await session({ base: DASHBOARD, out: OUT });

// The smallest element matching the selector whose text contains the words: its box, in page pixels.
async function find(selector, words) {
  return s.evaluate(`(() => {
    const words = ${JSON.stringify(words)};
    const found = [...document.querySelectorAll(${JSON.stringify(selector)})]
      .filter((e) => e.getBoundingClientRect().width > 0 && (words === null || e.textContent.includes(words)))
      .sort((a, b) => a.textContent.length - b.textContent.length)[0];
    if (!found) throw new Error("no " + words);
    const b = found.getBoundingClientRect();
    return { x: b.x + scrollX, y: b.y + scrollY, w: b.width, h: b.height };
  })()`);
}
// Waits until the test holds in the page, for 30 s at most.
const until = async (test) => {
  const ok = await s.evaluate(`new Promise((r) => { const t = setInterval(() => { if (${test}) { clearInterval(t); r(true); } }, 150); setTimeout(() => { clearInterval(t); r(false); }, 30000); })`);
  if (!ok) throw new Error(`timed out: ${test}`);
};
// A viewport tall enough for the whole page: Streamlit and Swagger scroll inside their own containers otherwise.
async function tall(height) {
  await s.send("Emulation.setDeviceMetricsOverride", { width: 1440, height, deviceScaleFactor: 2, mobile: false });
  await s.settle(800);
}
async function capture(name, height, boxes) {
  await s.shot(name);
  s.rects[name].height = height;
  for (const [key, [selector, words]] of Object.entries(boxes)) s.rects[name][key] = await find(selector, words);
}

// 1. The dashboard, model tab: the test against the baselines.
await tall(2000);
await s.go("/");
await until("document.querySelectorAll('[role=tab]').length >= 4");
await s.settle(3000);
await capture("d0-equipe", 2000, { onglet: ["[role=tab]", "Le modèle"] });
await s.click(await s.mark("[role=tab]", "Le modèle", "onglet-modele"));
await until("[...document.querySelectorAll('[data-testid=stDataFrame]')].some((e) => e.textContent.includes('Fréquences'))");
await s.settle(1500);
await capture("d1-modele", 2000, {
  onglet: ["[role=tab]", "Le modèle"],
  tableau: ["[data-testid=stDataFrame]", "Fréquences"],
  ecart: ["p", "Écart de log loss"],
});

// 2. The API documentation, with the prediction route.
await tall(1300);
await s.go("/docs", API);
await until("document.querySelector('.opblock-post')");
await s.settle(800);
await capture("a0-docs", 1300, { route: [".opblock-post .opblock-summary", "/predictions"] });

// The answer shown in the film: the API's own, for the same match.
const answer = await (await fetch(`${API}/predictions`, {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ home_team: "Spain", away_team: "France", neutral: true, tournament: "FIFA World Cup" }),
})).json();
writeFileSync(`${OUT}/api.js`, `window.FILM_API = ${JSON.stringify(answer)};\n`);

// Merge with the Prédicteur's boxes.
const previous = JSON.parse(readFileSync(`${OUT}/rects.json`, "utf8")).rects;
const rects = { ...Object.fromEntries(Object.entries(previous).filter(([name]) => name.startsWith("p"))), ...s.rects };
writeFileSync(`${OUT}/rects.json`, JSON.stringify({ rects }, null, 2));
writeFileSync(`${OUT}/rects.js`, `window.FILM_RECTS = ${JSON.stringify(rects)};\n`);
s.close();
