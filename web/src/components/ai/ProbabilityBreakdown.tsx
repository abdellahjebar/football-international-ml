// Adapted from GradientDeck "Context breakdown": one bar split into the three outcomes, with a detail line on hover
// or focus and a legend that names each part. The parts always add up to the whole, like a context window.
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { useState } from "react";

import { percent } from "../../lib/format";

export type Part = { id: string; name: string; value: number; color: string; detail: string };

export function ProbabilityBreakdown({ title, parts }: { title: string; parts: Part[] }) {
  const reduce = useReducedMotion();
  const [active, setActive] = useState<string | null>(null);
  const current = parts.find((part) => part.id === active);
  const likeliest = parts.reduce((best, part) => (part.value > best.value ? part : best));

  return (
    <section
      aria-label={title}
      className="w-full rounded-[22px] border border-zinc-200 bg-white p-5 shadow-[0_8px_30px_-12px_rgba(24,24,27,0.18)]"
    >
      <div className="flex items-baseline justify-between gap-3">
        <h2 className="text-[15px] font-semibold text-zinc-900">{title}</h2>
        <p className="text-[13px] text-zinc-600">
          Le plus probable : <span className="font-medium text-zinc-900">{likeliest.name}</span>
        </p>
      </div>

      <motion.div
        className="mt-4 flex h-11 w-full gap-[3px] overflow-hidden rounded-xl bg-zinc-900/[0.04] p-[3px]"
        style={{ originX: 0 }}
        initial={{ scaleX: 0.2, opacity: 0 }}
        animate={{ scaleX: 1, opacity: 1 }}
        transition={reduce ? { duration: 0 } : { type: "spring", stiffness: 140, damping: 24 }}
        onMouseLeave={() => setActive(null)}
      >
        {parts.map((part) => (
          <button
            key={part.id}
            type="button"
            aria-label={`${part.name} : ${percent(part.value)}`}
            onMouseEnter={() => setActive(part.id)}
            onFocus={() => setActive(part.id)}
            onBlur={() => setActive(null)}
            className={
              "h-full min-w-[3px] rounded-[8px] text-[13px] font-semibold tabular-nums text-white shadow-[inset_0_1px_0_rgba(255,255,255,0.25)] outline-none transition-opacity duration-150 focus-visible:ring-2 focus-visible:ring-zinc-900/40 " +
              (active !== null && active !== part.id ? "opacity-35" : "opacity-100")
            }
            style={{ flexGrow: part.value, flexBasis: 0, backgroundColor: part.color }}
          >
            {part.value >= 0.12 ? percent(part.value) : null}
          </button>
        ))}
      </motion.div>

      <div className="mt-3 h-[38px]" aria-live="polite">
        <AnimatePresence mode="wait" initial={false}>
          <motion.p
            key={current ? current.id : "summary"}
            initial={{ opacity: 0, y: 4 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -4 }}
            transition={{ duration: 0.14 }}
            className="text-[13px] leading-[19px] text-zinc-600"
          >
            {current ? (
              <>
                <span className="font-medium text-zinc-900">{current.name}</span>
                <span className="tabular-nums"> · {percent(current.value)}</span>
                <span className="block text-zinc-500">{current.detail}</span>
              </>
            ) : (
              <span className="text-zinc-500">Survolez une part pour son détail.</span>
            )}
          </motion.p>
        </AnimatePresence>
      </div>

      <ul className="mt-2 grid grid-cols-1 gap-x-6 border-t border-zinc-200 pt-3 sm:grid-cols-3">
        {parts.map((part) => (
          <li key={part.id} className="flex items-center gap-2 py-1 text-[13px]">
            <span className="size-2.5 shrink-0 rounded-[3px]" style={{ backgroundColor: part.color }} />
            <span className="text-zinc-700">{part.name}</span>
            <span className="ml-auto tabular-nums text-zinc-900">{percent(part.value)}</span>
          </li>
        ))}
      </ul>
    </section>
  );
}
