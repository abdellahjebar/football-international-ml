// Typed access to the API, through the /api prefix that nginx (or the Vite server) forwards to it.
// The types come from openapi.json, the contract the API writes: `npm run types` regenerates them.
import type { components } from "./schema";

type Schemas = components["schemas"];
export type Health = Schemas["Health"];
export type ModelInfo = Schemas["ModelInfo"];
export type TeamState = Schemas["TeamState"];
export type PredictionRequest = Schemas["PredictionRequest"];
export type Prediction = Schemas["PredictionResponse"];

/** An unknown team or competition: the API gives the closest known names. */
export type UnknownName = { field: string; name: string; message: string; suggestions: string[] };

export class ApiError extends Error {
  readonly status: number;
  readonly unknownNames: UnknownName[];

  constructor(status: number, message: string, unknownNames: UnknownName[] = []) {
    super(message);
    this.status = status;
    this.unknownNames = unknownNames;
  }
}

type ErrorItem = { loc?: (string | number)[]; msg?: string; type?: string; input?: unknown; suggestions?: string[] };

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api${path}`, init);
  } catch {
    throw new ApiError(0, "L'API ne répond pas.");
  }
  if (response.ok) return (await response.json()) as T;
  const body = (await response.json().catch(() => ({}))) as { detail?: ErrorItem[] | string };
  const items = Array.isArray(body.detail) ? body.detail : [];
  const unknownNames = items
    .filter((item) => item.type === "unknown_name")
    .map((item) => ({
      field: String(item.loc?.at(-1) ?? ""),
      name: String(item.input ?? ""),
      message: item.msg ?? "",
      suggestions: item.suggestions ?? [],
    }));
  // Pydantic prefixes the message of a validator with "Value error, ".
  const first = items[0]?.msg?.replace(/^Value error, /, "");
  const message = first ?? (typeof body.detail === "string" ? body.detail : `Erreur ${response.status}`);
  throw new ApiError(response.status, message, unknownNames);
}

export const api = {
  health: () => request<Health>("/health"),
  model: () => request<ModelInfo>("/model"),
  teams: () => request<TeamState[]>("/teams"),
  tournaments: () => request<string[]>("/tournaments"),
  predict: (body: PredictionRequest) =>
    request<Prediction>("/predictions", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
};
