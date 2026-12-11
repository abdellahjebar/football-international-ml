// Adapted from GradientDeck "Message error" (message-error-error): the retry button is optional, and the error can
// carry other content, such as the closest known names.
import { RotateCw, TriangleAlert } from "lucide-react";
import type { ReactNode } from "react";

type MessageErrorProps = { title: string; detail: string; onRetry?: () => void; children?: ReactNode };

export function MessageError({ title, detail, onRetry, children }: MessageErrorProps) {
  return (
    <div role="alert" className="flex items-start gap-3 rounded-2xl border border-red-500/20 bg-red-500/[0.05] p-3.5">
      <span className="grid size-8 shrink-0 place-items-center rounded-lg bg-red-500/10 text-red-600">
        <TriangleAlert className="size-4" aria-hidden />
      </span>
      <div className="min-w-0 flex-1 pt-0.5">
        <p className="text-[14px] font-medium text-zinc-900">{title}</p>
        <p className="mt-0.5 text-[13px] leading-[19px] text-zinc-600">{detail}</p>
        {children && <div className="mt-3">{children}</div>}
      </div>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="flex h-8 shrink-0 items-center gap-1.5 rounded-lg border border-zinc-200 bg-white px-3 text-[13px] font-medium text-zinc-900 shadow-[0_1px_2px_rgba(24,24,27,0.06)] transition hover:bg-zinc-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/50 active:scale-95"
        >
          <RotateCw className="size-3.5" aria-hidden />
          Réessayer
        </button>
      )}
    </div>
  );
}
