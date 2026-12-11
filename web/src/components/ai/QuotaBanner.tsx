// Adapted from GradientDeck "Quota banner" (quota-banner-warning): here the limit is the age of the data.
import { TriangleAlert } from "lucide-react";

type QuotaBannerProps = { title: string; detail: string };

export function QuotaBanner({ title, detail }: QuotaBannerProps) {
  return (
    <div
      role="status"
      className="relative w-full overflow-hidden rounded-[18px] border border-amber-500/25 bg-white p-4 shadow-[0_8px_30px_-12px_rgba(24,24,27,0.18)]"
    >
      <div className="pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-amber-500/40 to-transparent" />
      <div className="flex gap-3">
        <div className="grid size-9 shrink-0 place-items-center rounded-xl bg-amber-500/10 text-amber-700">
          <TriangleAlert className="size-[18px]" aria-hidden />
        </div>
        <div className="min-w-0 flex-1">
          <p className="text-[14px] font-medium text-zinc-900">{title}</p>
          <p className="mt-0.5 text-[13px] text-zinc-600">{detail}</p>
        </div>
      </div>
    </div>
  );
}
