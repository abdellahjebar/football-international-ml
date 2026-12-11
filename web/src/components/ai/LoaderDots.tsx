// Adapted from GradientDeck "Loader" (loader-dots) and "Text shimmer" (text-shimmer-sweep), in one status line.
import { motion, useReducedMotion } from "motion/react";

export function LoaderDots({ label }: { label: string }) {
  const reduce = useReducedMotion();
  const size = 6;

  return (
    <span role="status" className="inline-flex items-center gap-2.5 text-[14px]">
      <span aria-hidden className="flex items-center" style={{ gap: size * 0.7, height: size * 3 }}>
        {[0, 1, 2].map((i) => (
          <motion.span
            key={i}
            className="rounded-full bg-zinc-500"
            style={{ width: size, height: size }}
            animate={reduce ? { opacity: [0.35, 1, 0.35] } : { y: [0, -size * 0.9, 0], opacity: [0.45, 1, 0.45] }}
            transition={{ duration: 0.9, repeat: Infinity, ease: "easeInOut", delay: i * 0.14 }}
          />
        ))}
      </span>
      <motion.span
        className="inline-block bg-[linear-gradient(90deg,#71717a_0%,#71717a_40%,#18181b_50%,#71717a_60%,#71717a_100%)] bg-[length:250%_100%] bg-clip-text text-transparent"
        initial={{ backgroundPosition: "100% 0" }}
        animate={reduce ? undefined : { backgroundPosition: "0% 0" }}
        transition={{ duration: 1.8, ease: "linear", repeat: Infinity }}
      >
        {label}
      </motion.span>
    </span>
  );
}
