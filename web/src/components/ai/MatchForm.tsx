// Adapted from GradientDeck "Edit before run" (edit-before-run-arguments): every value of the match stays editable,
// with its field boxes, its switch and its run button, so one detail can be changed and the prediction run again.
import { ArrowLeftRight, Play } from "lucide-react";
import { motion, useReducedMotion } from "motion/react";
import { useId, type FormEvent } from "react";

export type Match = { home_team: string; away_team: string; tournament: string; neutral: boolean };

type MatchFormProps = {
  value: Match;
  onChange: (value: Match) => void;
  onSubmit: () => void;
  teams: string[];
  tournaments: string[];
  busy: boolean;
  invalid: Partial<Record<keyof Match, boolean>>;
};

const ring = "outline-none focus-visible:ring-2 focus-visible:ring-accent/50";
const box = "rounded-lg border bg-white shadow-[0_1px_2px_rgba(0,0,0,0.04)] transition-colors";
const boxBorder = (bad: boolean) =>
  bad ? "border-red-500/50" : "border-zinc-200 hover:border-zinc-300 focus-within:border-zinc-400";
const input = "h-10 w-full min-w-0 rounded-lg border-0 bg-transparent px-3 text-[14px] text-zinc-900 outline-none";

function Switch({ id, checked, onChange }: { id: string; checked: boolean; onChange: (value: boolean) => void }) {
  const reduce = useReducedMotion();
  return (
    <button
      id={id}
      type="button"
      role="switch"
      aria-checked={checked}
      onClick={() => onChange(!checked)}
      className={
        "relative h-5 w-9 shrink-0 rounded-full transition-colors focus-visible:ring-offset-2 " +
        (checked ? "bg-accent hover:bg-accent-strong " : "bg-zinc-300 hover:bg-zinc-400 ") +
        ring
      }
    >
      <motion.span
        className="absolute top-0.5 size-4 rounded-full bg-white shadow-[0_1px_2px_rgba(0,0,0,0.2)]"
        initial={false}
        animate={{ left: checked ? 18 : 2 }}
        transition={reduce ? { duration: 0 } : { type: "spring", stiffness: 480, damping: 38 }}
      />
    </button>
  );
}

export function MatchForm({ value, onChange, onSubmit, teams, tournaments, busy, invalid }: MatchFormProps) {
  const id = useId();
  const set = (patch: Partial<Match>) => onChange({ ...value, ...patch });

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!busy) onSubmit();
  }

  return (
    <form
      onSubmit={submit}
      aria-label="Match à prédire"
      className="rounded-[22px] border border-zinc-200 bg-white p-4 shadow-[0_8px_30px_-12px_rgba(24,24,27,0.18)]"
    >
      <datalist id={`${id}-teams`}>
        {teams.map((team) => (
          <option key={team} value={team} />
        ))}
      </datalist>
      <datalist id={`${id}-tournaments`}>
        {tournaments.map((tournament) => (
          <option key={tournament} value={tournament} />
        ))}
      </datalist>

      <div className="grid items-end gap-3 sm:grid-cols-[1fr_auto_1fr]">
        <label className="block">
          <span className="mb-1.5 block text-[12px] font-medium text-zinc-600">
            {value.neutral ? "Première équipe" : "Équipe à domicile"}
          </span>
          <span className={`block ${box} ${boxBorder(Boolean(invalid.home_team))}`}>
            <input
              className={input}
              list={`${id}-teams`}
              value={value.home_team}
              onChange={(event) => set({ home_team: event.target.value })}
              aria-invalid={invalid.home_team || undefined}
              autoComplete="off"
              required
            />
          </span>
        </label>
        <button
          type="button"
          onClick={() => set({ home_team: value.away_team, away_team: value.home_team })}
          aria-label="Inverser les deux équipes"
          className={`grid size-10 place-items-center justify-self-center rounded-xl text-zinc-500 transition hover:bg-zinc-100 hover:text-zinc-900 ${ring}`}
        >
          <ArrowLeftRight className="size-4" aria-hidden />
        </button>
        <label className="block">
          <span className="mb-1.5 block text-[12px] font-medium text-zinc-600">
            {value.neutral ? "Deuxième équipe" : "Équipe à l'extérieur"}
          </span>
          <span className={`block ${box} ${boxBorder(Boolean(invalid.away_team))}`}>
            <input
              className={input}
              list={`${id}-teams`}
              value={value.away_team}
              onChange={(event) => set({ away_team: event.target.value })}
              aria-invalid={invalid.away_team || undefined}
              autoComplete="off"
              required
            />
          </span>
        </label>
      </div>

      <div className="mt-3 grid items-end gap-3 sm:grid-cols-[1fr_auto]">
        <label className="block">
          <span className="mb-1.5 block text-[12px] font-medium text-zinc-600">Compétition</span>
          <span className={`block ${box} ${boxBorder(Boolean(invalid.tournament))}`}>
            <input
              className={input}
              list={`${id}-tournaments`}
              value={value.tournament}
              onChange={(event) => set({ tournament: event.target.value })}
              aria-invalid={invalid.tournament || undefined}
              autoComplete="off"
              required
            />
          </span>
        </label>
        <div className="flex h-10 items-center gap-2.5 px-1">
          <Switch id={`${id}-neutral`} checked={value.neutral} onChange={(neutral) => set({ neutral })} />
          <label htmlFor={`${id}-neutral`} className="text-[13.5px] text-zinc-700">
            Terrain neutre
          </label>
        </div>
      </div>

      <div className="mt-4 flex items-center justify-between gap-3 border-t border-zinc-100 pt-4">
        <p className="text-[12.5px] text-zinc-500">
          {value.neutral
            ? "Sur terrain neutre, l'ordre des équipes ne change rien."
            : "L'équipe à domicile reçoit environ 100 points d'Elo en plus."}
        </p>
        <button
          type="submit"
          disabled={busy}
          className={`flex h-9 shrink-0 items-center gap-1.5 rounded-xl bg-accent px-3.5 text-[13.5px] font-medium text-white transition hover:bg-accent-strong active:scale-[0.98] disabled:cursor-wait disabled:opacity-60 focus-visible:ring-offset-2 ${ring}`}
        >
          <Play className="size-3.5" aria-hidden />
          Prédire
        </button>
      </div>
    </form>
  );
}
