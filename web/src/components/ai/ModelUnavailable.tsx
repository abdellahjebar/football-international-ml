// Adapted from GradientDeck "Model unavailable": an automatic retry with its countdown, and a retry now button.
// The parent gives a new key after each attempt, so the countdown starts again.
import { CircleAlert, LoaderCircle, RefreshCw } from "lucide-react";
import { motion, useReducedMotion } from "motion/react";
import { useEffect, useState } from "react";

type ModelUnavailableProps = { onRetry: () => void; retrying: boolean; retryAfter?: number };

export function ModelUnavailable({ onRetry, retrying, retryAfter = 10 }: ModelUnavailableProps) {
  const reduce = useReducedMotion();
  const [left, setLeft] = useState(retryAfter);
  const r = 9;
  const c = 2 * Math.PI * r;

  useEffect(() => {
    if (retrying) return;
    if (left === 0) {
      onRetry();
      return;
    }
    const timer = setTimeout(() => setLeft((value) => value - 1), 1000);
    return () => clearTimeout(timer);
  }, [left, retrying, onRetry]);

  return (
    <div
      role="status"
      aria-live="polite"
      className="w-full rounded-[20px] border border-zinc-200 bg-white p-4 shadow-[0_8px_30px_-12px_rgba(24,24,27,0.18)]"
    >
      <div className="flex items-start gap-3">
        <div className="grid size-9 shrink-0 place-items-center rounded-xl bg-amber-500/10 text-amber-700">
          <CircleAlert className="size-[18px]" aria-hidden />
        </div>
        <div className="min-w-0 flex-1">
          <p className="text-[14px] font-medium text-zinc-900">L'API de prédiction ne répond pas</p>
          <p className="mt-0.5 text-[13px] leading-5 text-zinc-600">
            Elle démarre peut-être encore : le modèle se charge en quelques secondes avec{" "}
            <code className="text-[12px]">docker compose up</code>.
          </p>
        </div>
      </div>
      <button
        type="button"
        onClick={onRetry}
        disabled={retrying}
        className="mt-4 flex h-9 items-center justify-center gap-2 rounded-xl bg-zinc-100 pl-2 pr-3 text-[13px] font-medium text-zinc-900 outline-none transition hover:bg-zinc-200 focus-visible:ring-2 focus-visible:ring-accent/50 active:scale-[0.98] disabled:cursor-wait"
      >
        {retrying ? (
          <LoaderCircle className="size-[22px] animate-spin p-[3px] text-zinc-600" aria-hidden />
        ) : (
          <span className="relative grid size-[22px] place-items-center">
            <svg width="22" height="22" viewBox="0 0 22 22" className="absolute inset-0 -rotate-90" aria-hidden>
              <circle cx="11" cy="11" r={r} fill="none" className="stroke-zinc-300" strokeWidth="2" />
              <motion.circle
                cx="11"
                cy="11"
                r={r}
                fill="none"
                stroke="#124bff"
                strokeWidth="2"
                strokeLinecap="round"
                strokeDasharray={c}
                animate={{ strokeDashoffset: c * (1 - left / retryAfter) }}
                transition={reduce ? { duration: 0 } : { duration: 1, ease: "linear" }}
              />
            </svg>
            <RefreshCw className="size-3 text-zinc-700" aria-hidden />
          </span>
        )}
        {retrying ? (
          "Nouvel essai…"
        ) : (
          <span>
            Réessayer <span className="tabular-nums text-zinc-500">(automatique dans {left} s)</span>
          </span>
        )}
      </button>
    </div>
  );
}
