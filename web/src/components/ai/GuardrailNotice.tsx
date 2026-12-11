// Adapted from GradientDeck "Guardrail notice": a calm note with its reason one click away.
import { ChevronDown, ShieldCheck } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useId, useState } from "react";

type GuardrailNoticeProps = { title: string; reason: string };

export function GuardrailNotice({ title, reason }: GuardrailNoticeProps) {
  const [open, setOpen] = useState(false);
  const panelId = useId();

  return (
    <div className="w-full rounded-2xl border border-zinc-200 bg-zinc-50">
      <div className="flex items-center gap-3 px-3.5 py-3">
        <div className="grid size-7 shrink-0 place-items-center rounded-lg bg-sky-500/10 text-sky-700">
          <ShieldCheck className="size-4" aria-hidden />
        </div>
        <p className="min-w-0 flex-1 text-[13px] font-medium text-zinc-800">{title}</p>
        <button
          type="button"
          aria-expanded={open}
          aria-controls={panelId}
          onClick={() => setOpen((value) => !value)}
          className="flex h-7 shrink-0 items-center gap-1 rounded-lg px-2 text-[13px] text-zinc-600 outline-none transition hover:bg-zinc-100 hover:text-zinc-900 focus-visible:ring-2 focus-visible:ring-accent/50"
        >
          Pourquoi ?
          <motion.span animate={{ rotate: open ? 180 : 0 }} transition={{ type: "spring", stiffness: 480, damping: 38 }}>
            <ChevronDown className="size-3.5" aria-hidden />
          </motion.span>
        </button>
      </div>
      <AnimatePresence initial={false}>
        {open && (
          <motion.div
            id={panelId}
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ type: "spring", stiffness: 480, damping: 42 }}
            className="overflow-hidden"
          >
            <p className="border-t border-zinc-200 px-3.5 pb-3.5 pt-3 text-[13px] leading-5 text-zinc-600">{reason}</p>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
