// Adapted from GradientDeck "Suggestion chips" (suggestion-chips-chips): French labels, accent focus ring.
import { motion } from "motion/react";

type Suggestion = { id: string; label: string };

type SuggestionChipsProps = {
  label: string;
  suggestions: Suggestion[];
  onPick: (id: string) => void;
};

export function SuggestionChips({ label, suggestions, onPick }: SuggestionChipsProps) {
  return (
    <ul aria-label={label} className="flex flex-wrap gap-2">
      {suggestions.map((suggestion, index) => (
        <li key={suggestion.id}>
          <motion.button
            type="button"
            onClick={() => onPick(suggestion.id)}
            initial={{ opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ type: "spring", stiffness: 480, damping: 38, delay: index * 0.04 }}
            className="h-9 rounded-full border border-zinc-200 bg-white px-3.5 text-[13.5px] text-zinc-700 shadow-[0_1px_2px_rgba(24,24,27,0.05)] transition-colors hover:border-zinc-300 hover:bg-zinc-100 hover:text-zinc-900 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/50 active:scale-[0.97]"
          >
            {suggestion.label}
          </motion.button>
        </li>
      ))}
    </ul>
  );
}
