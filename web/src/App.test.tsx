import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi } from "vitest";

import { App } from "./App";

const health = {
  status: "ok",
  model: "Régression logistique",
  model_version: "daaa9aa869bf",
  trained_until: "2024-12-31",
  data_until: "2026-11-17",
  data_age_days: 24,
  data_stale: false,
  teams: 4,
};
const teams = ["Spain", "France", "Brazil", "Kárpátalja"].map((team) => ({ team, elo: 1800, matches: 100 }));
const tournaments = ["FIFA World Cup", "Friendly"];
const shift = { home_win: 0.1, draw: -0.02, away_win: -0.08 };

function prediction(body: Record<string, unknown>, extra: Record<string, unknown> = {}) {
  return {
    ...body,
    level: "world_cup",
    probabilities: { home_win: 0.6, draw: 0.22, away_win: 0.18 },
    most_likely: "home_win",
    home_elo: 2327.6,
    away_elo: 2141.1,
    data_until: "2026-11-17",
    explanation: {
      Elo: { home_win: 0.235, draw: -0.03, away_win: -0.205 },
      "Forme récente": shift,
      "Buts récents": shift,
      Expérience: shift,
      "Terrain neutre": shift,
      "Niveau de la compétition": shift,
    },
    warnings: [],
    model_version: "daaa9aa869bf",
    ...extra,
  };
}

const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status });

type Handler = (body: Record<string, unknown>) => Response;

/** A fake API: GET routes answer the fixtures, POST /predictions goes to `predict`. */
function serve(predict: Handler = (body) => json(prediction(body)), overrides: Record<string, unknown> = {}) {
  const routes: Record<string, unknown> = { "/api/health": health, "/api/teams": teams, "/api/tournaments": tournaments };
  Object.assign(routes, overrides);
  return vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
    const url = String(input);
    if (init?.method === "POST") return predict(JSON.parse(String(init.body)) as Record<string, unknown>);
    if (url in routes) return json(routes[url]);
    throw new TypeError(`Route inconnue : ${url}`);
  });
}

function sentBodies(fetch: ReturnType<typeof serve>) {
  return fetch.mock.calls
    .filter(([, init]) => init?.method === "POST")
    .map(([, init]) => JSON.parse(String(init?.body)) as Record<string, unknown>);
}

test("an example match gives its probabilities and what weighs in them", async () => {
  const fetch = serve();
  const user = userEvent.setup();
  render(<App />);

  await user.click(await screen.findByRole("button", { name: /Espagne – France/ }));

  const result = await screen.findByRole("article", { name: "Prédiction" });
  expect(within(result).getByRole("heading", { name: "Spain – France" })).toBeInTheDocument();
  expect(within(result).getByRole("button", { name: /Victoire de Spain : 60/ })).toBeInTheDocument();
  expect(within(result).getByRole("img", { name: /Elo : \+23,5 pts/ })).toBeInTheDocument();
  expect(sentBodies(fetch)).toEqual([
    { home_team: "Spain", away_team: "France", tournament: "FIFA World Cup", neutral: true },
  ]);
  expect(screen.getByText("daaa9aa869bf")).toBeInTheDocument();
});

test("the edited match is the one sent", async () => {
  const fetch = serve();
  const user = userEvent.setup();
  render(<App />);

  const home = await screen.findByRole("combobox", { name: "Équipe à domicile" });
  await user.clear(home);
  await user.type(home, "Spain");
  await user.click(screen.getByRole("switch", { name: "Terrain neutre" }));
  await user.click(screen.getByRole("button", { name: "Inverser les deux équipes" }));
  await user.click(screen.getByRole("button", { name: "Prédire" }));

  await screen.findByRole("article", { name: "Prédiction" });
  expect(sentBodies(fetch)).toEqual([{ home_team: "Brazil", away_team: "Spain", tournament: "Friendly", neutral: true }]);
});

test("an unknown team shows the closest names, and picking one predicts again", async () => {
  const fetch = serve((body) =>
    body.away_team === "Brasil"
      ? json(
          {
            detail: [
              {
                loc: ["body", "away_team"],
                msg: "Équipe inconnue : 'Brasil'.",
                type: "unknown_name",
                input: "Brasil",
                suggestions: ["Brazil"],
              },
            ],
          },
          422,
        )
      : json(prediction(body)),
  );
  const user = userEvent.setup();
  render(<App />);

  const away = await screen.findByRole("combobox", { name: "Équipe à l'extérieur" });
  await user.clear(away);
  await user.type(away, "Brasil");
  await user.click(screen.getByRole("button", { name: "Prédire" }));

  expect(await screen.findByRole("alert")).toHaveTextContent("« Brasil » n'est pas dans les données");
  expect(away).toHaveAttribute("aria-invalid", "true");
  await user.click(screen.getByRole("button", { name: "Brazil" }));

  await screen.findByRole("article", { name: "Prédiction" });
  expect(sentBodies(fetch).at(-1)).toMatchObject({ away_team: "Brazil" });
});

test("a refused request shows the message of the API", async () => {
  serve(() => json({ detail: [{ msg: "Value error, Une équipe ne peut pas jouer contre elle-même.", type: "value_error" }] }, 422));
  const user = userEvent.setup();
  render(<App />);

  await user.click(await screen.findByRole("button", { name: "Prédire" }));

  expect(await screen.findByRole("alert")).toHaveTextContent("Une équipe ne peut pas jouer contre elle-même.");
  expect(screen.getByRole("alert")).not.toHaveTextContent("Value error");
});

test("a provisional rating is flagged, with its reason on demand", async () => {
  const warning = "Elo provisoire pour Kárpátalja : 11 matchs joués, moins de 30.";
  serve((body) => json(prediction(body, { warnings: [warning] })));
  const user = userEvent.setup();
  render(<App />);

  await user.click(await screen.findByRole("button", { name: "Prédire" }));

  expect(await screen.findByText(warning)).toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: /Pourquoi/ }));
  expect(await screen.findByText(/tient pour provisoire/)).toBeInTheDocument();
});

test("stale data is announced", async () => {
  serve(undefined, { "/api/health": { ...health, data_age_days: 150, data_stale: true } });
  render(<App />);

  expect(await screen.findByText("Données vieilles de 150 jours")).toBeInTheDocument();
});

test("when the API is down, a retry loads the page", async () => {
  const fetch = vi.spyOn(globalThis, "fetch").mockRejectedValue(new TypeError("Failed to fetch"));
  const user = userEvent.setup();
  render(<App />);

  expect(await screen.findByText("L'API de prédiction ne répond pas")).toBeInTheDocument();
  fetch.mockRestore();
  serve();
  await user.click(screen.getByRole("button", { name: /Réessayer/ }));

  expect(await screen.findByRole("form", { name: "Match à prédire" })).toBeInTheDocument();
});
