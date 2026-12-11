// Adapted from GradientDeck "Chart" (chart-bar): same card, legend, hover and keyboard behaviour, but horizontal
// bars that diverge from zero, because an effect can raise or lower a probability.
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { useState, type KeyboardEvent } from "react";

import { OUTCOME_COLORS, points } from "../../lib/format";

export type Effect = { group: string; home_win: number; draw: number; away_win: number };

type EffectChartProps = { title: string; subtitle: string; effects: Effect[]; homeTeam: string; awayTeam: string };

export function EffectChart({ title, subtitle, effects, homeTeam, awayTeam }: EffectChartProps) {
  const reduce = useReducedMotion();
  const [active, setActive] = useState<number | null>(null);
  const rows = [...effects].sort((a, b) => Math.abs(b.home_win) - Math.abs(a.home_win));
  const scale = Math.max(0.01, ...rows.map((row) => Math.abs(row.home_win)));
  const summary = `${title}. ${rows.map((row) => `${row.group} : ${points(row.home_win)}`).join(", ")}.`;
  const tip = active !== null ? rows[active] : undefined;

  function onKey(event: KeyboardEvent<HTMLDivElement>) {
    if (event.key === "ArrowDown") setActive((a) => (a === null ? 0 : Math.min(rows.length - 1, a + 1)));
    else if (event.key === "ArrowUp") setActive((a) => (a === null ? rows.length - 1 : Math.max(0, a - 1)));
    else if (event.key === "Escape") setActive(null);
    else return;
    event.preventDefault();
  }

  return (
    <figure className="rounded-2xl border border-zinc-200 bg-white p-4 shadow-[0_8px_30px_-12px_rgba(24,24,27,0.18)]">
      <figcaption className="mb-3">
        <p className="text-[15px] font-semibold text-zinc-900">{title}</p>
        <p className="mt-0.5 text-[12.5px] text-zinc-500">{subtitle}</p>
      </figcaption>

      <div
        role="img"
        aria-label={summary}
        tabIndex={0}
        onKeyDown={onKey}
        onBlur={() => setActive(null)}
        onMouseLeave={() => setActive(null)}
        className="relative rounded-lg outline-none focus-visible:ring-2 focus-visible:ring-accent/50"
      >
        <ul aria-hidden className="space-y-1.5">
          {rows.map((row, index) => {
            // An effect that rounds to 0,0 pts on screen gets no bar either.
            const width = Math.abs(row.home_win) < 5e-4 ? 0 : (Math.abs(row.home_win) / scale) * 50;
            const positive = row.home_win >= 0;
            return (
              <li
                key={row.group}
                onMouseEnter={() => setActive(index)}
                className="grid grid-cols-[minmax(7rem,10rem)_1fr_4.5rem] items-center gap-3 text-[12.5px]"
                style={{ opacity: active !== null && active !== index ? 0.35 : 1, transition: "opacity 150ms" }}
              >
                <span className="truncate text-zinc-700">{row.group}</span>
                <span className="relative h-6">
                  <span className="absolute inset-y-0 left-1/2 w-px bg-zinc-300" />
                  <motion.span
                    className={"absolute inset-y-1 " + (positive ? "rounded-r-[4px]" : "rounded-l-[4px]")}
                    style={{
                      backgroundColor: positive ? OUTCOME_COLORS.home_win : OUTCOME_COLORS.away_win,
                      left: positive ? "50%" : undefined,
                      right: positive ? undefined : "50%",
                    }}
                    initial={{ width: 0 }}
                    animate={{ width: `${width}%` }}
                    transition={reduce ? { duration: 0 } : { type: "spring", stiffness: 480, damping: 38, delay: index * 0.03 }}
                  />
                </span>
                <span className="text-right tabular-nums text-zinc-900">{points(row.home_win)}</span>
              </li>
            );
          })}
        </ul>

        <AnimatePresence>
          {tip && (
            <motion.div
              key="tip"
              initial={{ opacity: 0, y: 4 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0 }}
              transition={{ type: "spring", stiffness: 480, damping: 38 }}
              className="pointer-events-none absolute right-[5.5rem] z-10 w-[210px] rounded-xl border border-zinc-200 bg-white/95 p-2.5 shadow-[0_12px_30px_-10px_rgba(24,24,27,0.25)] backdrop-blur"
              style={{ top: `calc(${(active ?? 0) * 1.875}rem + 1.75rem)` }}
              aria-live="polite"
            >
              <p className="text-[11px] font-medium text-zinc-500">{tip.group}</p>
              {(
                [
                  [`Victoire de ${homeTeam}`, tip.home_win, OUTCOME_COLORS.home_win],
                  ["Match nul", tip.draw, OUTCOME_COLORS.draw],
                  [`Victoire de ${awayTeam}`, tip.away_win, OUTCOME_COLORS.away_win],
                ] as const
              ).map(([label, value, color]) => (
                <p key={label} className="mt-1 flex items-center gap-1.5 text-[11.5px] text-zinc-700">
                  <span className="size-2 shrink-0 rounded-sm" style={{ background: color }} />
                  <span className="truncate">{label}</span>
                  <span className="ml-auto tabular-nums text-zinc-900">{points(value)}</span>
                </p>
              ))}
            </motion.div>
          )}
        </AnimatePresence>
      </div>

      <ul className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-[11.5px] text-zinc-600">
        <li className="flex items-center gap-1.5">
          <span className="size-2 rounded-sm" style={{ background: OUTCOME_COLORS.home_win }} />
          Fait monter les chances de victoire de {homeTeam}
        </li>
        <li className="flex items-center gap-1.5">
          <span className="size-2 rounded-sm" style={{ background: OUTCOME_COLORS.away_win }} />
          Les fait baisser
        </li>
      </ul>
    </figure>
  );
}
