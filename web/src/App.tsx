import { useEffect, useState } from "react";

import { api, type ApiError, type Health } from "./api/client";

const dateFormat = new Intl.DateTimeFormat("fr-FR", { dateStyle: "long" });

export function App() {
  const [health, setHealth] = useState<Health | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .health()
      .then(setHealth)
      .catch((reason: ApiError) => setError(reason.message));
  }, []);

  return (
    <div className="mx-auto flex min-h-screen max-w-3xl flex-col gap-8 px-4 py-10">
      <header>
        <h1 className="text-2xl font-semibold tracking-tight">Prédicteur</h1>
        <p className="mt-1 text-zinc-500">Qui va gagner le prochain match international, et pourquoi.</p>
      </header>
      <main className="flex-1">
        {error && <p role="alert">{error}</p>}
        {!error && !health && <p className="text-zinc-500">Chargement du modèle…</p>}
      </main>
      {health && (
        <footer className="text-sm text-zinc-500">
          {health.model}, version <code>{health.model_version}</code>. Données jusqu'au{" "}
          {dateFormat.format(new Date(health.data_until))}.
        </footer>
      )}
    </div>
  );
}
