import { useCallback, useEffect, useState } from "react";

import { api, ApiError, type Health, type Prediction } from "./api/client";
import { EffectChart } from "./components/ai/EffectChart";
import { GuardrailNotice } from "./components/ai/GuardrailNotice";
import { LoaderDots } from "./components/ai/LoaderDots";
import { MatchForm, type Match } from "./components/ai/MatchForm";
import { MessageError } from "./components/ai/MessageError";
import { ModelUnavailable } from "./components/ai/ModelUnavailable";
import { ProbabilityBreakdown } from "./components/ai/ProbabilityBreakdown";
import { QuotaBanner } from "./components/ai/QuotaBanner";
import { SuggestionChips } from "./components/ai/SuggestionChips";
import { integer, LEVEL_NAMES, longDate, OUTCOME_COLORS } from "./lib/format";

const MODEL_CARD = "https://github.com/abdellahjebar/football-international-ml/blob/main/models/MODEL_CARD.md";

type Example = { id: string; label: string; match: Match };

const EXAMPLES: Example[] = [
  {
    id: "france-brazil",
    label: "France – Brésil, en amical",
    match: { home_team: "France", away_team: "Brazil", tournament: "Friendly", neutral: false },
  },
  {
    id: "spain-france",
    label: "Espagne – France, Coupe du monde, terrain neutre",
    match: { home_team: "Spain", away_team: "France", tournament: "FIFA World Cup", neutral: true },
  },
  {
    id: "morocco-senegal",
    label: "Maroc – Sénégal, Coupe d'Afrique",
    match: { home_team: "Morocco", away_team: "Senegal", tournament: "African Cup of Nations", neutral: false },
  },
  {
    id: "san-marino-england",
    label: "Saint-Marin – Angleterre, qualifications",
    match: { home_team: "San Marino", away_team: "England", tournament: "FIFA World Cup qualification", neutral: false },
  },
];
const FIRST_EXAMPLE: Example = EXAMPLES[0] as Example;

type Boot =
  | { status: "loading" | "down" }
  | { status: "ready"; health: Health; teams: string[]; tournaments: string[] };

async function fetchBoot(): Promise<Boot> {
  try {
    const [health, teams, tournaments] = await Promise.all([api.health(), api.teams(), api.tournaments()]);
    const names = teams.map((team) => team.team).sort((a, b) => a.localeCompare(b));
    return { status: "ready", health, teams: names, tournaments };
  } catch {
    return { status: "down" };
  }
}

type Outcome =
  | { status: "idle" | "loading" }
  | { status: "done"; match: Match; prediction: Prediction }
  | { status: "error"; match: Match; error: ApiError };

export function App() {
  const [boot, setBoot] = useState<Boot>({ status: "loading" });
  const [retrying, setRetrying] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [match, setMatch] = useState<Match>(FIRST_EXAMPLE.match);
  const [outcome, setOutcome] = useState<Outcome>({ status: "idle" });

  useEffect(() => {
    let live = true;
    void fetchBoot().then((next) => live && setBoot(next));
    return () => {
      live = false;
    };
  }, []);

  const retry = useCallback(() => {
    setRetrying(true);
    void fetchBoot().then((next) => {
      setBoot(next);
      setRetrying(false);
      setAttempt((count) => count + 1);
    });
  }, []);

  async function predict(next: Match) {
    setMatch(next);
    setOutcome({ status: "loading" });
    try {
      setOutcome({ status: "done", match: next, prediction: await api.predict(next) });
    } catch (error) {
      const failure = error instanceof ApiError ? error : new ApiError(0, "Erreur inattendue.");
      setOutcome({ status: "error", match: next, error: failure });
    }
  }

  const invalid =
    outcome.status === "error"
      ? Object.fromEntries(outcome.error.unknownNames.map((unknown) => [unknown.field, true]))
      : {};

  return (
    <div className="mx-auto flex min-h-screen max-w-3xl flex-col gap-6 px-4 py-10">
      <header>
        <h1 className="text-2xl font-semibold tracking-tight">Prédicteur</h1>
        <p className="mt-1 text-zinc-600">Qui va gagner le prochain match international, et pourquoi.</p>
      </header>

      <main className="flex flex-1 flex-col gap-5">
        {boot.status === "loading" && <LoaderDots label="Chargement du modèle…" />}
        {boot.status === "down" && <ModelUnavailable key={attempt} onRetry={retry} retrying={retrying} />}
        {boot.status === "ready" && (
          <>
            {boot.health.data_stale && (
              <QuotaBanner
                title={`Données vieilles de ${integer(boot.health.data_age_days)} jours`}
                detail="Au moins une fenêtre internationale manque : l'Elo des équipes ne compte pas leurs derniers matchs."
              />
            )}
            <section aria-labelledby="examples" className="flex flex-col gap-2.5">
              <h2 id="examples" className="text-[13px] font-medium text-zinc-600">
                Essayer un match
              </h2>
              <SuggestionChips
                label="Matchs d'exemple"
                suggestions={EXAMPLES}
                onPick={(id) => {
                  const example = EXAMPLES.find((candidate) => candidate.id === id);
                  if (example) void predict(example.match);
                }}
              />
            </section>
            <MatchForm
              value={match}
              onChange={setMatch}
              onSubmit={() => void predict(match)}
              teams={boot.teams}
              tournaments={boot.tournaments}
              busy={outcome.status === "loading"}
              invalid={invalid}
            />
            <div aria-live="polite" className="flex flex-col gap-4">
              {outcome.status === "loading" && <LoaderDots label="Calcul des probabilités…" />}
              {outcome.status === "error" && (
                <PredictionError outcome={outcome} onPick={(fixed) => void predict(fixed)} />
              )}
              {outcome.status === "done" && <Result match={outcome.match} prediction={outcome.prediction} />}
            </div>
          </>
        )}
      </main>

      {boot.status === "ready" && (
        <footer className="border-t border-zinc-200 pt-4 text-[13px] text-zinc-500">
          {boot.health.model}, version <code>{boot.health.model_version}</code>, entraînée jusqu'au{" "}
          {longDate(boot.health.trained_until)}. Équipes dans leur état du {longDate(boot.health.data_until)}.{" "}
          <a className="text-accent underline-offset-2 hover:underline" href={MODEL_CARD}>
            Fiche du modèle
          </a>
        </footer>
      )}
    </div>
  );
}

function PredictionError({
  outcome,
  onPick,
}: {
  outcome: Extract<Outcome, { status: "error" }>;
  onPick: (match: Match) => void;
}) {
  const { error, match } = outcome;
  if (error.status === 0) {
    return <MessageError title="L'API ne répond pas" detail={error.message} onRetry={() => onPick(match)} />;
  }
  const unknown = error.unknownNames[0];
  if (!unknown) return <MessageError title="Prédiction impossible" detail={error.message} />;
  return (
    <MessageError
      title={`« ${unknown.name} » n'est pas dans les données`}
      detail={
        unknown.suggestions.length ? "Vouliez-vous dire :" : "Aucun nom proche : les noms sont ceux des données, en anglais."
      }
    >
      {unknown.suggestions.length > 0 && (
        <SuggestionChips
          label="Noms proches"
          suggestions={unknown.suggestions.map((name) => ({ id: name, label: name }))}
          onPick={(name) => onPick({ ...match, [unknown.field]: name })}
        />
      )}
    </MessageError>
  );
}

function Result({ match, prediction }: { match: Match; prediction: Prediction }) {
  const { home_team: home, away_team: away, probabilities } = prediction;
  const ground = prediction.neutral ? "terrain neutre" : `à domicile pour ${home}`;
  const effects = Object.entries(prediction.explanation).map(([group, shift]) => ({ group, ...shift }));

  return (
    <article aria-label="Prédiction" className="flex flex-col gap-4">
      <div>
        <h2 className="text-xl font-semibold tracking-tight">
          {home} – {away}
        </h2>
        <p className="text-[13.5px] text-zinc-600">
          {match.tournament} ({LEVEL_NAMES[prediction.level] ?? prediction.level}), {ground}.
        </p>
      </div>
      <ProbabilityBreakdown
        title="Probabilités"
        parts={[
          {
            id: "home_win",
            name: `Victoire de ${home}`,
            value: probabilities.home_win,
            color: OUTCOME_COLORS.home_win,
            detail: `Elo de ${home} : ${integer(prediction.home_elo)}`,
          },
          {
            id: "draw",
            name: "Match nul",
            value: probabilities.draw,
            color: OUTCOME_COLORS.draw,
            detail: `Écart d'Elo : ${integer(Math.abs(prediction.home_elo - prediction.away_elo))} points`,
          },
          {
            id: "away_win",
            name: `Victoire de ${away}`,
            value: probabilities.away_win,
            color: OUTCOME_COLORS.away_win,
            detail: `Elo de ${away} : ${integer(prediction.away_elo)}`,
          },
        ]}
      />
      {prediction.warnings.map((warning) => (
        <GuardrailNotice
          key={warning}
          title={warning}
          reason="Le World Football Elo tient pour provisoire la note d'une équipe de moins de 30 matchs : elle bouge encore beaucoup d'un match à l'autre, et le modèle se trompe plus souvent sur ces équipes (voir la fiche du modèle)."
        />
      ))}
      <EffectChart
        title="Ce qui pèse dans la prédiction"
        subtitle="Effet de chaque groupe de variables : la prédiction moins la prédiction où ce groupe prend sa valeur d'un match moyen. Les effets ne s'additionnent pas exactement."
        effects={effects}
        homeTeam={home}
        awayTeam={away}
      />
    </article>
  );
}
