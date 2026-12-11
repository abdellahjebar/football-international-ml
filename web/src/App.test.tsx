import { render, screen } from "@testing-library/react";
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
  teams: 337,
};

function respond(body: unknown, status = 200) {
  return vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response(JSON.stringify(body), { status }));
}

test("shows the served model and the date of the data", async () => {
  const fetch = respond(health);

  render(<App />);

  expect(await screen.findByText("daaa9aa869bf")).toBeInTheDocument();
  expect(screen.getByText(/17 novembre 2026/)).toBeInTheDocument();
  expect(fetch).toHaveBeenCalledWith("/api/health", undefined);
});

test("says so when the API does not answer", async () => {
  vi.spyOn(globalThis, "fetch").mockRejectedValue(new TypeError("Failed to fetch"));

  render(<App />);

  expect(await screen.findByRole("alert")).toHaveTextContent("L'API ne répond pas.");
});
