// French formats: narrow no-break spaces, decimal commas and true minus signs come from Intl.
const percentFormat = new Intl.NumberFormat("fr-FR", { style: "percent", maximumFractionDigits: 0 });
const pointsFormat = new Intl.NumberFormat("fr-FR", {
  minimumFractionDigits: 1,
  maximumFractionDigits: 1,
  signDisplay: "exceptZero",
});
const integerFormat = new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 0 });
const dateFormat = new Intl.DateTimeFormat("fr-FR", { dateStyle: "long" });

export const percent = (value: number) => percentFormat.format(value);
/** A difference of probabilities, in percentage points. */
export const points = (value: number) => `${pointsFormat.format(100 * value)} pts`;
export const integer = (value: number) => integerFormat.format(value);
export const longDate = (iso: string) => dateFormat.format(new Date(iso));

export const LEVEL_NAMES: Record<string, string> = {
  world_cup: "Coupe du monde",
  continental: "championnat continental",
  qualifier: "qualifications ou Ligue des nations",
  tournament: "autre tournoi",
  friendly: "match amical",
};

/** Colours of the outcomes, the same in every part of the screen: blue for the home side, orange for the other. */
// Each one reaches 3:1 against the page (WCAG 1.4.11), and every coloured mark also carries a text label.
export const OUTCOME_COLORS = { home_win: "#124bff", draw: "#71717a", away_win: "#e0601a" } as const;
